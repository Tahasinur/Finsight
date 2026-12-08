"""Planning tools (Should I Buy This?, Budget Helper, Money Rules, Goals, FinSight AI) without Streamlit."""

from __future__ import annotations

from calendar import monthrange
from dataclasses import asdict
from datetime import date
from functools import lru_cache

import pandas as pd

from models.budget_csp import optimize_budget_csp
from models.goal_astar import plan_savings_goal
from models.purchase_classifier import (
    CATEGORY_IMPACT_WEIGHTS,
    CLASS_NAMES,
    predict_purchase,
    simulate_goal_impact,
    train_purchase_models,
)
from models.rule_engine import evaluate_financial_rules
from models.spending_clustering import fit_spending_clusters
from utils.calculations import format_currency, monthly_financial_metrics, transaction_fingerprint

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
FEATURE_LABELS = {
    "item_cost_balance_ratio": "Price / available balance",
    "item_cost_monthly_income_ratio": "Price / monthly income",
    "days_left_in_month": "Days left this month",
    "goal_urgency": "Purchase urgency (1-5)",
    "category_impact_weight": "Category effect on spending",
    "monthly_expense_ratio": "Monthly expenses / income",
    "savings_rate": "Recorded savings rate",
    "discretionary_spending_share": "Discretionary spending share",
    "nearest_goal_days_left": "Days to selected goal",
    "goal_gap_ratio": "Selected goal still unfunded",
    "consumer_heavy_flag": "Heavy Consumer profile flag",
    "consumer_light_flag": "Light Consumer profile flag",
    "consumer_balanced_flag": "Balanced Consumer profile flag",
}


@lru_cache(maxsize=1)
def purchase_models():
    """The demo-trained purchase classifiers, trained once per process."""
    return train_purchase_models()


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
) -> dict:
    if not item_name.strip():
        raise ValueError("Add an item name so the result is easy to review.")
    if price <= 0:
        raise ValueError("Enter a price greater than zero.")
    if balance <= 0:
        raise ValueError("Enter a positive available balance before evaluating affordability.")
    if category not in CATEGORY_IMPACT_WEIGHTS:
        raise ValueError("Choose one of the listed categories.")
    models = purchase_models()
    goals = context["goals"]
    nearest = min(goals, key=lambda g: g["deadline_date"]) if goals else None
    nearest_days = days_until(nearest["deadline_date"], today) if nearest else 3650
    nearest_gap = goal_gap(nearest) if nearest else 0.0
    shared = dict(
        current_balance=balance,
        days_left_in_month=days_left,
        goal_urgency=urgency,
        category=category,
        monthly_income=context["monthly_income"],
        monthly_expenses=context["monthly_expenses"],
        savings_rate=context["savings_rate"],
        discretionary_spending_share=context["discretionary_share"],
        nearest_goal_days_left=nearest_days,
        goal_gap_ratio=nearest_gap,
        consumer_type=context["consumer_type"],
    )
    prediction = predict_purchase(models, item_cost=price, **shared)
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
    if prediction["verdict"] in {"Better Wait", "No"}:
        alternative = _alternative(models, prediction["verdict"], price, shared)
    run = {
        "item_name": item_name.strip(),
        "price": float(price),
        "balance": float(balance),
        "category": category,
        "prediction": prediction,
        "consumer_type": context["consumer_type"],
        "goal": goal,
        "goal_impact": impact,
        "alternative": alternative,
        "transaction_fingerprint": transaction_fingerprint(frame),
    }
    run["reasons"] = purchase_reasons(run)
    run["feature_table"] = [
        {"input": FEATURE_LABELS.get(key, key), "value": value} for key, value in prediction["features"].items()
    ]
    run["training_rows"] = models.training_rows
    run["test_rows"] = models.test_rows
    return run


def _alternative(models, verdict: str, price: float, shared: dict) -> str:
    order = {name: position for position, name in enumerate(CLASS_NAMES)}
    for discount in [0.85, 0.70, 0.55, 0.40, 0.25]:
        alternative_price = round(price * discount, 2)
        result = predict_purchase(models, item_cost=alternative_price, **shared)
        if order[result["verdict"]] < order[verdict]:
            return (
                f"A lower-cost option near {format_currency(alternative_price)} shifts the demo model's verdict to "
                f"{result['verdict']}. Compare the real price and your priorities before deciding."
            )
    return "Consider waiting until your available balance or monthly savings capacity is stronger, then run the check again."


def purchase_reasons(run: dict) -> list[str]:
    features = run["prediction"]["features"]
    reasons = [
        f"This purchase is {features['item_cost_balance_ratio']:.0%} of the available balance you entered.",
        f"Recorded monthly expenses are {features['monthly_expense_ratio']:.0%} of income and the recorded savings rate is {features['savings_rate']:.0%}.",
    ]
    flags = [
        name
        for name, field in [
            ("Heavy Consumer", "consumer_heavy_flag"),
            ("Light Consumer", "consumer_light_flag"),
            ("Balanced Consumer", "consumer_balanced_flag"),
        ]
        if features[field] == 1
    ]
    if flags:
        reasons.append(f"Your recent monthly spending patterns cluster as {flags[0]}.")
    else:
        reasons.append("There is not enough monthly history to assign a consumer profile; the model received no profile flag.")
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
        {"priority": rule["priority"], "source": f"Money Rule {rule['rule_id']}", "text": rule["recommendation"]}
        for rule in triggered_rules
        if rule["priority"] != "Positive"
    ]
    if purchase_run is not None:
        verdict = purchase_run["prediction"]["logistic_regression"]["predicted_class"]
        if verdict in {"Better Wait", "No"}:
            actions.append(
                {
                    "priority": "High" if verdict == "No" else "Medium",
                    "source": "Purchase estimate",
                    "text": f"Review {purchase_run['item_name']} before proceeding; the demo-trained estimate returned {verdict}.",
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
                        "source": "Budget Helper",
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
