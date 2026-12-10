"""Planning tools (Should I Buy This?, Budget Helper, Money Rules, Goals, FinSight AI) for the API."""

from __future__ import annotations

from calendar import monthrange
from dataclasses import asdict
from datetime import date

import pandas as pd

from models.budget_csp import optimize_budget_csp
from models.goal_astar import plan_savings_goal
from models.purchase_impact import CATEGORY_IMPACT_WEIGHTS, simulate_goal_impact
from models.rule_engine import evaluate_financial_rules
from models.spending_clustering import fit_spending_clusters
from utils.calculations import format_currency, monthly_financial_metrics, transaction_fingerprint

# Limits for the purchase check. These are common personal-finance rules of thumb, not learned values,
# and are awaiting team sign-off (docs/BUY_ADVISOR.md explains each one).
SHARE_OF_BALANCE_WATCH = 0.20  # price above this share of the available balance: watch
SHARE_OF_BALANCE_FAIL = 1.00  # price above the whole balance: fail
BUFFER_MONTHS_WATCH = 3.0  # fewer months of recorded spending left afterwards: watch
BUFFER_MONTHS_FAIL = 1.0  # fewer than this: fail
EARN_BACK_MONTHS_WATCH = 1.0  # more months of surplus needed to earn the price back: watch
EARN_BACK_MONTHS_FAIL = 3.0  # more than this: fail
CLASS_NAMES = ["Strong Yes", "Cautious Yes", "Better Wait", "No"]  # best to worst
BUDGET_KEYS = [
    "housing",
    "food",
    "transportation",
    "health",
    "education",
    "debt_payment",
    "emergency_reserve",
    "discretionary",
    "savings",
]
PRIORITY_ORDER = {"High": 0, "Medium": 1, "Low": 2, "Positive": 3}
def latest_month_metrics(frame: pd.DataFrame) -> dict | None:
    monthly = monthly_financial_metrics(frame)
    if monthly.empty:
        return None
    latest = monthly.iloc[-1]
    return {key: latest[key] for key in latest.index}


def debt_payment_in_latest_month(frame: pd.DataFrame, month) -> float:
    latest_month = frame.loc[frame["date"].dt.to_period("M").dt.to_timestamp() == month]
    expenses = latest_month.loc[latest_month["type"] == "expense"]
    mask = expenses["description"].astype("string").str.contains("debt payment", case=False, na=False)
    return float(expenses.loc[mask, "amount"].sum())


def consumer_type(frame: pd.DataFrame) -> tuple[str, str | None]:
    try:
        signature = transaction_fingerprint(frame) if not frame.empty else None
        return fit_spending_clusters(frame, fingerprint=signature).latest_profile, None
    except ValueError as error:
        return "Unknown", f"A spending pattern needs at least three distinct months of transactions. {error}"


# ---------------------------------------------------------------- Should I Buy This?

def days_until(deadline: str, today: date) -> int:
    return max(0, (date.fromisoformat(deadline) - today).days)


def goal_gap(goal: dict) -> float:
    target = float(goal["target_amount"])
    return max(0.0, min(1.0, (target - float(goal["current_savings"])) / target)) if target > 0 else 0.0


def open_goals(goals: list[dict], today: date) -> list[dict]:
    return [
        goal
        for goal in goals
        if date.fromisoformat(goal["deadline_date"]) >= today and float(goal["current_savings"]) < float(goal["target_amount"])
    ]


def purchase_context(frame: pd.DataFrame, initial_balance: float, goals: list[dict], today: date) -> dict:
    latest = latest_month_metrics(frame)
    income = float(latest["income"]) if latest else 0.0
    expenses = float(latest["expenses"]) if latest else 0.0
    savings_rate = float(latest["savings_ratio"]) if latest and pd.notna(latest["savings_ratio"]) else 0.0
    discretionary = float(latest["discretionary_ratio"]) if latest and pd.notna(latest["discretionary_ratio"]) else 0.0
    net = 0.0
    if not frame.empty:
        net = float(frame.loc[frame["type"] == "income", "amount"].sum() - frame.loc[frame["type"] == "expense", "amount"].sum())
    profile, profile_note = consumer_type(frame)
    month_days = monthrange(today.year, today.month)[1]
    return {
        "monthly_income": income,
        "monthly_expenses": expenses,
        "savings_rate": savings_rate,
        "discretionary_share": discretionary,
        "ledger_balance": round(max(0.0, initial_balance + net), 2),
        "consumer_type": profile,
        "consumer_note": profile_note,
        "days_left_default": max(0, month_days - today.day),
        "categories": list(CATEGORY_IMPACT_WEIGHTS),
        "goals": open_goals(goals, today),
    }


def check_purchase(
    frame: pd.DataFrame,
    context: dict,
    *,
    item_name: str,
    category: str,
    price: float,
    balance: float,
    days_left: int,
    urgency: int,
    goal: dict | None,
    today: date,
    risk: dict | None = None,
) -> dict:
    """Affordability arithmetic plus the person's latest Risk Score. Every check is shown."""
    if not item_name.strip():
        raise ValueError("Add an item name so the result is easy to review.")
    if price <= 0:
        raise ValueError("Enter a price greater than zero.")
    if balance <= 0:
        raise ValueError("Enter a positive available balance before evaluating affordability.")
    if category not in CATEGORY_IMPACT_WEIGHTS:
        raise ValueError("Choose one of the listed categories.")

    income, expenses = context["monthly_income"], context["monthly_expenses"]
    checks = affordability_checks(price, balance, income, expenses, risk)
    verdict = verdict_from(checks)
    impact = None
    if goal:
        impact = simulate_goal_impact(
            price,
            float(goal["target_amount"]),
            float(goal["current_savings"]),
            days_until(goal["deadline_date"], today),
            float(goal["monthly_saving_limit"]),
        )
    alternative = None
    if verdict in {"Better Wait", "No"}:
        alternative = _alternative(verdict, price, balance, income, expenses, risk)
    run = {
        "item_name": item_name.strip(),
        "price": float(price),
        "balance": float(balance),
        "category": category,
        "urgency": int(urgency),
        "days_left": int(days_left),
        "prediction": {"verdict": verdict},
        "checks": checks,
        "consumer_type": context["consumer_type"],
        "risk": None if risk is None else {"probability": risk["probability"], "band": risk["band"], "flagged": risk["flagged"]},
        "goal": goal,
        "goal_impact": impact,
        "alternative": alternative,
        "transaction_fingerprint": transaction_fingerprint(frame),
    }
    run["reasons"] = purchase_reasons(run)
    return run


def affordability_checks(price: float, balance: float, income: float, expenses: float, risk: dict | None) -> list[dict]:
    """Each check is pass, warn or fail with the number it was decided on."""
    surplus = income - expenses
    left = balance - price
    checks = []

    def add(name: str, status: str, detail: str) -> None:
        checks.append({"check": name, "status": status, "detail": detail})

    share = price / balance
    add(
        "Share of available balance",
        "fail" if share > SHARE_OF_BALANCE_FAIL else "warn" if share > SHARE_OF_BALANCE_WATCH else "pass",
        f"The price is {share:.0%} of your available {format_currency(balance)}.",
    )
    if expenses > 0:
        months = left / expenses
        add(
            "Safety buffer afterwards",
            "fail" if months < BUFFER_MONTHS_FAIL else "warn" if months < BUFFER_MONTHS_WATCH else "pass",
            f"{format_currency(max(left, 0))} would remain, about {max(months, 0):.1f} months of your recorded spending.",
        )
    else:
        add("Safety buffer afterwards", "warn", "No spending is recorded, so the buffer cannot be measured.")
    if surplus > 0:
        recover = price / surplus
        add(
            "Time to earn it back",
            "fail" if recover > EARN_BACK_MONTHS_FAIL else "warn" if recover > EARN_BACK_MONTHS_WATCH else "pass",
            f"Your latest month left {format_currency(surplus)}, so this is {recover:.1f} months of surplus.",
        )
    else:
        add("Time to earn it back", "fail", "Your latest recorded month left no surplus.")
    if risk is None:
        add("Repayment risk", "unknown", "No Risk Score yet. Fill in the Risk Score page to include it.")
    else:
        status = "fail" if risk["flagged"] else "warn" if risk["probability"] >= risk["base_rate"] else "pass"
        add("Repayment risk", status, f"Your Risk Score estimates a {risk['probability']:.0%} chance of a missed card payment ({risk['band']}).")
    return checks


def verdict_from(checks: list[dict]) -> str:
    fails = sum(1 for c in checks if c["status"] == "fail")
    warns = sum(1 for c in checks if c["status"] == "warn")
    if checks[0]["status"] == "fail" or fails >= 3:
        return "No"
    if fails:
        return "Better Wait"
    if warns:
        return "Cautious Yes"
    return "Strong Yes"


def _alternative(verdict: str, price: float, balance: float, income: float, expenses: float, risk: dict | None) -> str:
    order = {name: position for position, name in enumerate(CLASS_NAMES)}
    for discount in [0.85, 0.70, 0.55, 0.40, 0.25]:
        cheaper = round(price * discount, 2)
        result = verdict_from(affordability_checks(cheaper, balance, income, expenses, risk))
        if order[result] < order[verdict]:
            return f"At about {format_currency(cheaper)} the same checks give {result}. Compare the real price and your priorities before deciding."
    return "Consider waiting until your balance or monthly surplus is stronger, then run the check again."


def purchase_reasons(run: dict) -> list[str]:
    flagged = [c["detail"] for c in run["checks"] if c["status"] in {"fail", "warn"}]
    reasons = flagged or ["Every affordability check passed."]
    goal, impact = run.get("goal"), run.get("goal_impact")
    if goal and impact:
        if impact["extra_months"] is not None:
            reasons.append(f"At the goal's saved monthly pace, this could add about {impact['extra_months']} month(s) to {goal['goal_name']}.")
        else:
            reasons.append(f"The selected goal has no monthly saving pace, so the deadline effect for {goal['goal_name']} cannot be timed yet.")
    return reasons


# ---------------------------------------------------------------- Budget Helper

def budget_defaults(frame: pd.DataFrame, expense_categories: list[str]) -> dict[str, float]:
    defaults = {"monthly_income": 0.0, **{key: 0.0 for key in BUDGET_KEYS}}
    metrics = monthly_financial_metrics(frame)
    if metrics.empty:
        return defaults
    latest = metrics.iloc[-1]
    defaults["monthly_income"] = float(latest["income"])
    defaults["savings"] = max(0.0, float(latest["remaining_balance"]))
    month_frame = frame.loc[frame["date"].dt.to_period("M").dt.to_timestamp() == latest["month"]]
    expenses = month_frame.loc[month_frame["type"] == "expense"]
    standard = {"Housing": "housing", "Food": "food", "Transportation": "transportation", "Health": "health", "Education": "education"}
    for category, key in standard.items():
        defaults[key] = float(expenses.loc[expenses["category"] == category, "amount"].sum())
    categories = expense_categories or expenses["category"].dropna().unique().tolist()
    defaults["discretionary"] = float(
        sum(expenses.loc[expenses["category"] == cat, "amount"].sum() for cat in categories if cat not in standard)
    )
    defaults["debt_payment"] = debt_payment_in_latest_month(frame, latest["month"])
    return {key: round(value, 2) for key, value in defaults.items()}


def latest_month_by_category(frame: pd.DataFrame) -> dict:
    if frame.empty:
        return {"month": None, "spend": {}}
    latest = frame["date"].max().to_period("M")
    month = frame.loc[(frame["date"].dt.to_period("M") == latest) & (frame["type"] == "expense")]
    spend = month.groupby("category")["amount"].sum().round(2).to_dict()
    return {"month": latest.strftime("%B %Y"), "spend": {str(k): float(v) for k, v in spend.items()}}


def run_budget(frame: pd.DataFrame, income: float, targets: dict[str, float]) -> dict:
    clean = {key: float(targets.get(key, 0.0)) for key in BUDGET_KEYS}
    result = optimize_budget_csp(float(income), clean)
    return {
        "monthly_income": float(income),
        "targets": clean,
        "result": result,
        "transaction_fingerprint": transaction_fingerprint(frame),
    }


# ---------------------------------------------------------------- Money Rules

def rules_context(frame: pd.DataFrame) -> dict:
    latest = latest_month_metrics(frame)
    if latest is None:
        return {"month": None, "metrics": {}, "debt_payment": 0.0}
    return {
        "month": latest["month"].strftime("%B %Y"),
        "metrics": {
            "income": float(latest["income"]),
            "savings_ratio": float(latest["savings_ratio"]),
            "discretionary_ratio": float(latest["discretionary_ratio"]),
            "monthly_burn_rate": float(latest["monthly_burn_rate"]),
        },
        "debt_payment": round(debt_payment_in_latest_month(frame, latest["month"]), 2),
    }


def run_rules(frame: pd.DataFrame, thresholds, reserve_current: float, reserve_target: float, debt_payment: float) -> dict:
    metrics = rules_context(frame)["metrics"]
    rules = evaluate_financial_rules(
        metrics,
        emergency_reserve_current=reserve_current,
        emergency_reserve_target=reserve_target,
        monthly_debt_payment=debt_payment,
        thresholds=thresholds,
    )
    return {
        "metrics": metrics,
        "reserve_current": float(reserve_current),
        "reserve_target": float(reserve_target),
        "debt_payment": float(debt_payment),
        "thresholds": thresholds.to_dict(),
        "rules": [asdict(rule) for rule in rules],
        "transaction_fingerprint": transaction_fingerprint(frame),
    }


PERCENT_RULES = {"R01", "R02", "R03", "R05", "R06"}


# ---------------------------------------------------------------- Goals

def goal_baseline(frame: pd.DataFrame) -> float:
    monthly = monthly_financial_metrics(frame)
    return round(max(0.0, float(monthly.iloc[-1]["remaining_balance"])), 2) if not monthly.empty else 0.0


def run_goal(frame: pd.DataFrame, *, goal_name: str, target_amount: float, current_savings: float, max_monthly_saving: float, lifestyle_cut: float | None, deadline: date) -> dict:
    baseline = goal_baseline(frame)
    result = plan_savings_goal(
        goal_name,
        target_amount,
        current_savings,
        max_monthly_saving,
        baseline_monthly_savings=baseline,
        maximum_lifestyle_cut=lifestyle_cut,
    )
    late = bool(result.goal_month and result.goal_month > deadline.replace(day=1))
    return {
        "goal_name": goal_name.strip(),
        "target_amount": float(target_amount),
        "current_savings": float(current_savings),
        "maximum_monthly_saving": float(max_monthly_saving),
        "baseline_monthly_savings": baseline,
        "maximum_lifestyle_cut": lifestyle_cut,
        "deadline": deadline.isoformat(),
        "reaches_after_deadline": late,
        "result": result,
        "transaction_fingerprint": transaction_fingerprint(frame),
    }


# ---------------------------------------------------------------- FinSight AI

def guidance_actions(triggered_rules: list[dict], purchase_run: dict | None, budget_run: dict | None, goal_run: dict | None) -> list[dict]:
    actions = [
        {"priority": rule["priority"], "source": f"Financial Rule {rule['rule_id']}", "text": rule["recommendation"]}
        for rule in triggered_rules
        if rule["priority"] != "Positive"
    ]
    if purchase_run is not None:
        verdict = purchase_run["prediction"]["verdict"]
        if verdict in {"Better Wait", "No"}:
            actions.append(
                {
                    "priority": "High" if verdict == "No" else "Medium",
                    "source": "Purchase check",
                    "text": f"Review {purchase_run['item_name']} before proceeding; the affordability check returned {verdict}.",
                }
            )
    if budget_run is not None and _get(budget_run["result"], "feasible"):
        allocations = _get(budget_run["result"], "allocations") or {}
        for variable, label in [("emergency_reserve", "emergency reserve"), ("savings", "savings")]:
            amount = allocations.get(variable, 0.0)
            if amount > 0:
                actions.append(
                    {
                        "priority": "Medium",
                        "source": "Budget Planner",
                        "text": f"Use the searched allocation of {format_currency(amount)} for {label} within the feasible monthly budget.",
                    }
                )
    if goal_run is not None and _get(goal_run["result"], "feasible") and _get(goal_run["result"], "path_length"):
        path = _get(goal_run["result"], "selected_path")
        if len(path) > 1:
            actions.append(
                {
                    "priority": "Medium",
                    "source": "Goals",
                    "text": f"Follow the first planned contribution of {format_currency(path[1]['monthly_saving'])} toward {_get(goal_run['result'], 'goal_name')}.",
                }
            )
    actions.sort(key=lambda action: (PRIORITY_ORDER.get(action["priority"], 4), action["source"]))
    return actions[:3]


def _get(obj, name):
    return obj.get(name) if isinstance(obj, dict) else getattr(obj, name, None)
