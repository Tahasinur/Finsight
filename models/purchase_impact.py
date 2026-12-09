"""Goal-impact arithmetic and the spending categories the Buy Advisor accepts."""

from __future__ import annotations

import numpy as np

# Categories offered in "Should I Buy This?". The weights are kept for reference and are not used to score.
CATEGORY_IMPACT_WEIGHTS = {
    "Housing": 1.0,
    "Food": 0.9,
    "Transportation": 0.75,
    "Entertainment": 0.35,
    "Health": 1.0,
    "Education": 0.7,
    "Other": 0.5,
}


def simulate_goal_impact(
    price: float,
    goal_target: float,
    goal_current_savings: float,
    goal_days_left: int,
    monthly_savings_capacity: float,
) -> dict:
    """Compare a goal plan with and without the purchase under an explicit assumption."""
    if price <= 0 or goal_target <= 0 or goal_current_savings < 0 or goal_days_left <= 0:
        raise ValueError("Purchase price, goal target, and deadline must be positive; savings cannot be negative.")
    months_left = max(1, int(np.ceil(goal_days_left / 30)))
    remaining = max(0.0, goal_target - goal_current_savings)
    if monthly_savings_capacity <= 0:
        return {
            "available": True,
            "baseline_months": None,
            "after_purchase_months": None,
            "extra_months": None,
            "extra_monthly_savings": price / months_left,
            "months_to_deadline": months_left,
        }
    baseline_months = int(np.ceil(remaining / monthly_savings_capacity))
    after_purchase_months = int(np.ceil((remaining + price) / monthly_savings_capacity))
    return {
        "available": True,
        "baseline_months": baseline_months,
        "after_purchase_months": after_purchase_months,
        "extra_months": max(0, after_purchase_months - baseline_months),
        "extra_monthly_savings": price / months_left,
        "months_to_deadline": months_left,
    }
