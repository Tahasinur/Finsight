"""Turn saved results into one readable line each for the Activity History page."""

from __future__ import annotations

from utils.calculations import format_currency


def _risk(payload: dict) -> tuple[str, str]:
    result = payload["result"]
    return f"{result['probability']:.0%} chance of a missed payment", f"{result['band']} risk"


def _purchase(payload: dict) -> tuple[str, str]:
    return f"{payload['item_name']} · {format_currency(payload['price'])}", payload["prediction"]["verdict"]


def _budget(payload: dict) -> tuple[str, str]:
    found = "A plan fits the limits" if payload["result"]["feasible"] else "No plan fits the limits"
    return f"Budget for {format_currency(payload['monthly_income'])} a month", found


def _goal(payload: dict) -> tuple[str, str]:
    result = payload["result"]
    detail = f"{result['path_length']} months" if result["feasible"] else "No route fits the saving limit"
    return f"{result['goal_name']} · {format_currency(result['target_amount'])}", detail


def _rules(payload: dict) -> tuple[str, str]:
    triggered = sum(1 for rule in payload["rules"] if rule["result"] == "Triggered")
    return "Financial rules review", f"{triggered} of {len(payload['rules'])} rules triggered"


KINDS = {
    "risk_score": ("risk", _risk),
    "purchase_advisor": ("purchase", _purchase),
    "budget_optimizer": ("budget", _budget),
    "goal_planner": ("goals", _goal),
    "rule_advisor": ("rules", _rules),
}


def history_entries(runs: list[dict]) -> list[dict]:
    entries = []
    for run in runs:
        kind = KINDS.get(run["module"])
        if kind is None:
            continue
        try:
            title, detail = kind[1](run["payload"])
        except (KeyError, TypeError, ValueError):
            continue  # saved by an older version with a different shape
        entries.append({"id": run["id"], "type": kind[0], "title": title, "detail": detail, "created_at": run["created_at"]})
    return entries
