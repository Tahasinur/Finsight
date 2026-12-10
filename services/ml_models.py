"""Use the models that ``python -m ml.train`` saved to ``artifacts/``.

Every function returns ``None`` when its artifact is missing, so the app can say
"model not connected" instead of inventing a result.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

EDUCATION_OPTIONS = {"Graduate school": 1, "University": 2, "High school": 3, "Other": 4}
STATUS_OPTIONS = ["Paid on time", "1 month late", "2 months late", "3+ months late"]
SPEND_COLUMNS = ["transaction_id", "date", "type", "category", "amount", "description"]


# ---------------------------------------------------------------- loading

@lru_cache(maxsize=16)
def _load(path: str, modified: float):
    if path.endswith(".json"):
        return json.loads(Path(path).read_text(encoding="utf-8"))
    import joblib

    # Only files this project's own training script wrote are ever loaded.
    return joblib.load(path)


def load_artifact(artifacts_dir: Path, *parts: str):
    """The artifact, reloaded only when the file changes; ``None`` if it does not exist."""
    path = Path(artifacts_dir).joinpath(*parts)
    if not path.is_file():
        return None
    return _load(str(path), path.stat().st_mtime)


# ---------------------------------------------------------------- Risk Score

def card_row(credit_limit: float, age: int, education: str, history: list[dict]) -> pd.DataFrame:
    """One person's six months (oldest first) in the UCI column layout (month 1 = most recent)."""
    if len(history) != 6:
        raise ValueError("Enter exactly six months of card history.")
    if credit_limit <= 0:
        raise ValueError("Credit limit must be greater than zero.")
    row = {"LIMIT_BAL": float(credit_limit), "AGE": int(age), "EDUCATION": EDUCATION_OPTIONS.get(education, 4)}
    for month, entry in enumerate(reversed(history), start=1):
        bill, paid = float(entry["bill"]), float(entry["paid"])
        delay = STATUS_OPTIONS.index(entry["status"]) if entry["status"] in STATUS_OPTIONS else 0
        if delay:
            status = delay
        elif bill <= 0:
            status = -2  # nothing spent
        elif paid >= bill:
            status = -1  # paid in full
        else:
            status = 0  # paid part, rest carried over
        row[f"PAY_{month}"] = status
        row[f"BILL_AMT{month}"] = bill
        row[f"PAY_AMT{month}"] = paid
    return pd.DataFrame([row])


def risk_band(probability: float, base_rate: float, threshold: float) -> str:
    if probability >= max(threshold, 2 * base_rate):
        return "High"
    if probability >= threshold:
        return "Elevated"
    if probability >= base_rate * 0.75:
        return "Moderate"
    return "Low"


def score_risk(artifacts_dir: Path, credit_limit: float, age: int, education: str, history: list[dict]) -> dict | None:
    bundle = load_artifact(artifacts_dir, "risk", "model.joblib")
    if bundle is None:
        return None
    from ml.risk import FEATURE_GROUPS, risk_frame

    features = risk_frame(card_row(credit_limit, age, education, history))
    # One extra row per group, with that group swapped for the typical person's values.
    variants = [features]
    for columns in FEATURE_GROUPS.values():
        variant = features.copy()
        for column in columns:
            variant[column] = bundle["typical"][column]
        variant["EDUCATION"] = variant["EDUCATION"].astype(int)
        variants.append(variant)
    probabilities = bundle["model"].predict_proba(pd.concat(variants, ignore_index=True))[:, 1]
    probability = float(probabilities[0])
    reasons = sorted(
        ({"factor": name, "effect": float(probability - without)} for name, without in zip(FEATURE_GROUPS, probabilities[1:])),
        key=lambda item: -abs(item["effect"]),
    )
    return {
        "probability": probability,
        "band": risk_band(probability, bundle["default_rate"], bundle["threshold"]),
        "flagged": bool(probability >= bundle["threshold"]),
        "threshold": bundle["threshold"],
        "base_rate": bundle["default_rate"],
        "model": bundle["chosen_model"],
        "test_roc_auc": bundle["test"]["roc_auc"],
        "reasons": reasons,
    }


# ---------------------------------------------------------------- Spending Profile segment

def assign_segment(artifacts_dir: Path, credit_limit: float, age: int, education: str, history: list[dict]) -> dict | None:
    model = load_artifact(artifacts_dir, "clustering", "uci_behaviour_segments.joblib")
    metrics = load_artifact(artifacts_dir, "clustering", "uci_behaviour_metrics.json")
    if model is None or metrics is None:
        return None
    from ml.features import add_engineered_features

    row = add_engineered_features(card_row(credit_limit, age, education, history))
    assigned = model.assign(row).iloc[0]
    segment = int(assigned["segment"])
    columns = model.feature_set.columns
    profiles = metrics["profiles"]
    return {
        "segment": segment,
        "name": str(assigned["segment_name"]),
        "you": {column: float(row.iloc[0][column]) for column in columns},
        "segments": profiles,
        "algorithm": metrics["final_algorithm"],
        "people": metrics["rows"],
    }


# ---------------------------------------------------------------- Smart Categorization

# The training data has labels the app's built-in list lacks.
LABEL_FALLBACKS = {"Travel": "Transportation"}


def suggest_categories(artifacts_dir: Path, descriptions: list[str], types: list[str]) -> list[tuple[str, float]] | None:
    bundle = load_artifact(artifacts_dir, "categorizer", "model.joblib")
    if bundle is None:
        return None
    from ml.categorizer import predict_categories

    distinct = list(dict.fromkeys(zip(descriptions, types)))
    answers = dict(zip(distinct, predict_categories(bundle, [d for d, _ in distinct], [t for _, t in distinct])))
    return [answers[pair] for pair in zip(descriptions, types)]


def history_categories(ledger: pd.DataFrame) -> dict[str, tuple[str, float, int]]:
    """For each merchant in the ledger: its usual category, how consistent that is, and how many payments."""
    from ml.text_data import merchant_key
    from services.ledger import needs_review

    if ledger.empty or "description" not in ledger:
        return {}
    labelled = ledger.loc[~needs_review(ledger["category"]) & (ledger["description"].fillna("").astype(str).str.strip() != "")]
    table: dict[str, tuple[str, float, int]] = {}
    keys = labelled["description"].astype(str).map(merchant_key)
    for (key, kind), group in labelled.groupby([keys, labelled["type"]]):
        counts = group["category"].value_counts()
        table[f"{kind}|{key}"] = (str(counts.index[0]), float(counts.iloc[0] / counts.sum()), int(counts.sum()))
    return table


def suggest_with_history(artifacts_dir: Path, ledger: pd.DataFrame, descriptions: list[str], types: list[str]) -> list[tuple[str, float, str]] | None:
    """(category, confidence, source) for each description: the person's own habit first, then the model."""
    from ml.text_data import merchant_key

    model = suggest_categories(artifacts_dir, descriptions, types)
    history = history_categories(ledger)
    if model is None and not history:
        return None
    out = []
    for position, (description, kind) in enumerate(zip(descriptions, types)):
        known = history.get(f"{kind}|{merchant_key(description)}")
        if known and known[2] >= 2 and known[1] >= 0.8:
            out.append((known[0], known[1], "your history"))
        elif model is not None:
            out.append((model[position][0], model[position][1], "model"))
        else:
            out.append(("", 0.0, "none"))
    return out


def usable_category(label: str, transaction_type: str, allowed: dict[str, list[str]]) -> str | None:
    """The account's own category for a model label, or None if it has no equivalent."""
    options = allowed.get(transaction_type, [])
    for name in (label, LABEL_FALLBACKS.get(label)):
        if name in options:
            return name
    return None


# ---------------------------------------------------------------- Unusual transactions

def flag_unusual(artifacts_dir: Path, ledger: pd.DataFrame) -> dict | None:
    settings = load_artifact(artifacts_dir, "anomaly", "settings.json")
    if settings is None:
        return None
    from ml.anomaly import MIN_HISTORY, anomaly_scores, explain_payments, payment_features

    expenses = ledger.loc[ledger["type"] == "expense"].dropna(subset=["date", "amount"]) if not ledger.empty else ledger
    result = {"min_history": MIN_HISTORY, "checked": int(len(expenses)), "ready": len(expenses) >= MIN_HISTORY, "threshold": settings["threshold"], "flags": []}
    # How the flag did in offline testing, so the page can say how far to trust it.
    metrics = load_artifact(artifacts_dir, "anomaly", "metrics.json")
    if metrics:
        forest = metrics["evaluation"][0]
        result["tested"] = {"precision": forest["precision"], "recall": forest["recall"], "roc_auc": forest["roc_auc"]}
    if not result["ready"]:
        return result
    expenses = expenses.reset_index(drop=True)
    features = payment_features(expenses["date"], expenses["amount"], expenses["description"], expenses["category"])
    scores = anomaly_scores(features, settings["params"])
    flagged = np.flatnonzero(scores >= settings["threshold"])
    ordered = sorted(flagged, key=lambda i: -scores[i])
    for row, reason in zip(ordered, explain_payments(features, [features.index[i] for i in ordered])):
        record = expenses.iloc[row]
        result["flags"].append(
            {
                "date": record["date"],
                "description": record["description"],
                "category": record["category"],
                "amount": float(record["amount"]),
                "score": float(scores[row]),
                "reason": reason,
            }
        )
    return result
