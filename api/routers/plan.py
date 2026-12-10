"""Should I Buy This?, Budget Helper, Money Rules, Goals and the FinSight AI brief."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field

from api.deps import Session, current_session
from services import advisors
from services.serialize import to_jsonable
from utils.auth import (
    deactivate_user_goal,
    get_latest_analysis_run,
    get_user_categories,
    get_user_goals,
    get_user_preferences,
    get_user_thresholds,
    save_analysis_run,
    save_user_goal,
)
from utils.calculations import monthly_financial_metrics, transaction_fingerprint

router = APIRouter(tags=["plan"])

MODULES = {
    "purchase": "purchase_advisor",
    "budget": "budget_optimizer",
    "rules": "rule_advisor",
    "goals": "goal_planner",
}


def _latest(session: Session, key: str, fingerprint: str) -> dict | None:
    run = get_latest_analysis_run(session.user_id, MODULES[key], session.db_path)
    if run is None:
        return None
    payload = to_jsonable(run)
    payload["stale"] = run.get("transaction_fingerprint") != fingerprint
    return payload


def _persist(session: Session, key: str, run: dict) -> dict:
    save_analysis_run(session.user_id, MODULES[key], run["transaction_fingerprint"], run, session.db_path)
    payload = to_jsonable(run)
    payload["stale"] = False
    return payload


def _bad(error: Exception) -> HTTPException:
    return HTTPException(status.HTTP_400_BAD_REQUEST, str(error))


# ---------------------------------------------------------------- Should I Buy This?

class PurchaseBody(BaseModel):
    item_name: str = Field(max_length=100)
    category: str
    price: float
    balance: float
    days_left: int = Field(ge=0, le=31)
    urgency: int = Field(ge=1, le=5)
    goal_id: str | None = None


def _purchase_context(session: Session, frame):
    preferences = get_user_preferences(session.user_id, session.db_path)
    goals = get_user_goals(session.user_id, session.db_path, active_only=True)
    return advisors.purchase_context(frame, float(preferences["initial_balance"] or 0.0), goals, date.today())


@router.get("/plan/purchase")
def purchase_page(session: Session = Depends(current_session)) -> dict:
    frame = session.ledger()
    context = _purchase_context(session, frame)
    latest = _latest(session, "purchase", transaction_fingerprint(frame))
    saved = get_latest_analysis_run(session.user_id, "risk_score", session.db_path)
    return {
        "context": to_jsonable(context),
        "risk": to_jsonable(saved["result"]) if saved else None,
        # Results saved by the earlier demo classifier have a different shape.
        "latest": latest if latest and "checks" in latest else None,
    }


@router.post("/plan/purchase")
def check_purchase(body: PurchaseBody, session: Session = Depends(current_session)) -> dict:
    frame = session.ledger()
    context = _purchase_context(session, frame)
    goal = next((g for g in context["goals"] if g["goal_id"] == body.goal_id), None) if body.goal_id else None
    if body.goal_id and goal is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "That goal is no longer open.")
    saved = get_latest_analysis_run(session.user_id, "risk_score", session.db_path)
    try:
        run = advisors.check_purchase(
            frame,
            context,
            item_name=body.item_name,
            category=body.category,
            price=body.price,
            balance=body.balance,
            days_left=body.days_left,
            urgency=body.urgency,
            goal=goal,
            today=date.today(),
            risk=saved["result"] if saved else None,
        )
    except ValueError as error:
        raise _bad(error) from None
    return _persist(session, "purchase", run)


# ---------------------------------------------------------------- Budget Helper

class BudgetBody(BaseModel):
    monthly_income: float = Field(ge=0)
    targets: dict[str, float]


@router.get("/plan/budget")
def budget_page(session: Session = Depends(current_session)) -> dict:
    frame = session.ledger()
    categories = get_user_categories(session.user_id, session.db_path).get("expense", [])
    return {
        "defaults": advisors.budget_defaults(frame, categories),
        "keys": advisors.BUDGET_KEYS,
        "latest_month": advisors.latest_month_by_category(frame),
        "latest": _latest(session, "budget", transaction_fingerprint(frame)),
    }


@router.post("/plan/budget")
def run_budget(body: BudgetBody, session: Session = Depends(current_session)) -> dict:
    unknown = set(body.targets) - set(advisors.BUDGET_KEYS)
    if unknown:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Unknown budget targets: {', '.join(sorted(unknown))}.")
    if any(value < 0 for value in body.targets.values()):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Budget targets cannot be negative.")
    frame = session.ledger()
    try:
        run = advisors.run_budget(frame, body.monthly_income, body.targets)
    except ValueError as error:
        raise _bad(error) from None
    return _persist(session, "budget", run)


# ---------------------------------------------------------------- Money Rules

class RulesBody(BaseModel):
    reserve_current: float = Field(ge=0)
    reserve_target: float = Field(ge=0)
    debt_payment: float = Field(ge=0)


@router.get("/plan/rules")
def rules_page(session: Session = Depends(current_session)) -> dict:
    frame = session.ledger()
    return {
        "context": advisors.rules_context(frame),
        "thresholds": get_user_thresholds(session.user_id, session.db_path).to_dict(),
        "percent_rules": sorted(advisors.PERCENT_RULES),
        "latest": _latest(session, "rules", transaction_fingerprint(frame)),
    }


@router.post("/plan/rules")
def run_rules(body: RulesBody, session: Session = Depends(current_session)) -> dict:
    frame = session.ledger()
    thresholds = get_user_thresholds(session.user_id, session.db_path)
    try:
        run = advisors.run_rules(frame, thresholds, body.reserve_current, body.reserve_target, body.debt_payment)
    except ValueError as error:
        raise _bad(error) from None
    return _persist(session, "rules", run)


# ---------------------------------------------------------------- Goals

class GoalBody(BaseModel):
    goal_name: str = Field(max_length=100)
    target_amount: float = Field(ge=0)
    current_savings: float = Field(ge=0)
    max_monthly_saving: float = Field(ge=0)
    lifestyle_cut: float | None = Field(default=None, ge=0)
    deadline: date


@router.get("/plan/goals")
def goals_page(session: Session = Depends(current_session)) -> dict:
    frame = session.ledger()
    return {
        "baseline": advisors.goal_baseline(frame),
        "goals": get_user_goals(session.user_id, session.db_path, active_only=True),
        "latest": _latest(session, "goals", transaction_fingerprint(frame)),
    }


@router.post("/plan/goals")
def plan_goal(body: GoalBody, session: Session = Depends(current_session)) -> dict:
    if body.deadline < date.today():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Choose a deadline from today onward.")
    frame = session.ledger()
    try:
        run = advisors.run_goal(
            frame,
            goal_name=body.goal_name,
            target_amount=body.target_amount,
            current_savings=body.current_savings,
            max_monthly_saving=body.max_monthly_saving,
            lifestyle_cut=body.lifestyle_cut,
            deadline=body.deadline,
        )
        saved = save_user_goal(
            session.user_id,
            body.goal_name,
            body.target_amount,
            body.current_savings,
            body.max_monthly_saving,
            body.deadline,
            session.db_path,
        )
    except ValueError as error:
        raise _bad(error) from None
    run["saved_goal_id"] = saved["goal_id"]
    return _persist(session, "goals", run)


@router.delete("/plan/goals/{goal_id}", status_code=status.HTTP_204_NO_CONTENT)
def archive_goal(goal_id: str, session: Session = Depends(current_session)) -> Response:
    try:
        deactivate_user_goal(session.user_id, goal_id, session.db_path)
    except (KeyError, ValueError) as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------- FinSight AI

@router.get("/ai/brief")
def brief(session: Session = Depends(current_session)) -> dict:
    frame = session.ledger()
    fingerprint = transaction_fingerprint(frame)
    runs, stale = {}, []
    labels = {"purchase": "Purchase Check", "budget": "Budget Planner", "rules": "Financial Rules", "goals": "Goals"}
    for key in MODULES:
        run = _latest(session, key, fingerprint)
        if run is None or (key == "purchase" and "checks" not in run):
            continue
        if run["stale"]:
            stale.append(labels[key])
        else:
            runs[key] = run

    monthly = monthly_financial_metrics(frame)
    summary = None
    if not monthly.empty:
        latest = monthly.iloc[-1]
        summary = to_jsonable(
            {
                "month": latest["month"],
                "income": latest["income"],
                "expenses": latest["expenses"],
                "remaining_balance": latest["remaining_balance"],
                "savings_ratio": latest["savings_ratio"],
                "monthly_burn_rate": latest["monthly_burn_rate"],
                "discretionary_ratio": latest["discretionary_ratio"],
                "ledger_rows": len(frame),
            }
        )
    profile, profile_note = advisors.consumer_type(frame) if not frame.empty else ("Unknown", "Add transactions first.")
    triggered = [rule for rule in runs["rules"]["rules"] if rule["result"] == "Triggered"] if "rules" in runs else []
    return {
        "summary": summary,
        "spending_pattern": {"profile": profile, "note": profile_note},
        "stale": stale,
        "runs": runs,
        "triggered_rules": triggered,
        "actions": advisors.guidance_actions(triggered, runs.get("purchase"), runs.get("budget"), runs.get("goals")),
    }
