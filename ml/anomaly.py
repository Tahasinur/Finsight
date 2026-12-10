"""Unusual Spend: an Isolation Forest over one person's own payments.

There is nothing to train ahead of time: the forest is fitted on the person's history when
they open the page. What is decided offline, on simulated users with injected strangers'
purchases (PersonaLedger), is which settings to use and how high a score must be to flag.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.ensemble import IsolationForest
from sklearn.metrics import average_precision_score, precision_score, recall_score, roc_auc_score

from ml.anomaly_data import user_split
from ml.splits import RANDOM_SEED

MIN_HISTORY = 20
FEATURES = [
    "log_amount",
    "vs_usual",
    "vs_category",
    "category_rarity",
    "merchant_rarity",
    "merchant_count",
    "category_count",
    "merchant_once",
    "days_since_merchant",
    "gap_before",
    "gap_after",
    "weekend",
]
FEATURE_REASONS = {
    "log_amount": "the amount itself is out of the ordinary",
    "vs_usual": "it is far from your usual payment size",
    "vs_category": "it is far from what you usually pay in this category",
    "category_rarity": "you rarely spend in this category",
    "merchant_rarity": "you have seldom or never paid this merchant",
    "merchant_count": "you have seldom or never paid this merchant",
    "category_count": "you rarely spend in this category",
    "merchant_once": "this is the only payment to that merchant in your history",
    "gap_before": "it came after an unusually long or short quiet spell",
    "gap_after": "it was followed by an unusually long or short quiet spell",
    "days_since_merchant": "the gap since you last paid them is unusual",
    "weekend": "the timing differs from your habit",
}
# The settings tried on the tuning users.
GRID = [{"n_estimators": 100, "max_samples": 64}, {"n_estimators": 100, "max_samples": 256}, {"n_estimators": 200, "max_samples": 128}]


def payment_features(dates: pd.Series, amounts: pd.Series, merchants: pd.Series, categories: pd.Series) -> pd.DataFrame:
    """One row of features per payment, relative to this person's own history."""
    frame = pd.DataFrame(
        {
            # Whole days only: the app's ledger has dates, not times.
            "date": pd.to_datetime(dates).dt.normalize().to_numpy(),
            "amount": np.asarray(amounts, dtype=float),
            "merchant": merchants.fillna("").astype(str).str.strip().str.casefold().to_numpy(),
            "category": categories.fillna("").astype(str).str.strip().str.casefold().to_numpy(),
        }
    )
    log_amount = np.log1p(frame["amount"].clip(lower=0))
    category_median = log_amount.groupby(frame["category"]).transform("median")
    category_count = frame.groupby("category")["amount"].transform("size")
    merchant_count = frame.groupby("merchant")["amount"].transform("size")
    gap = frame.sort_values("date", kind="stable").groupby("merchant")["date"].diff().dt.days.reindex(frame.index)
    order = frame["date"].argsort(kind="stable").to_numpy()
    days = frame["date"].to_numpy()[order]
    gap_before, gap_after = np.zeros(len(frame)), np.zeros(len(frame))
    step = np.diff(days).astype("timedelta64[D]").astype(float)
    gap_before[order[1:]] = step
    gap_after[order[:-1]] = step
    out = pd.DataFrame(
        {
            "log_amount": log_amount,
            "vs_usual": log_amount - log_amount.median(),
            "vs_category": log_amount - category_median,
            "category_rarity": 1 - category_count / len(frame),
            "merchant_rarity": 1 / merchant_count,
            "merchant_count": np.log(merchant_count),
            "category_count": np.log(category_count),
            "merchant_once": (merchant_count == 1).astype(float),
            "gap_before": np.log1p(gap_before),
            "gap_after": np.log1p(gap_after),
            "days_since_merchant": np.log1p(gap.fillna(gap.max() if gap.notna().any() else 0).clip(lower=0)),
            "weekend": (frame["date"].dt.day_of_week >= 5).astype(float),
        }
    )
    return out[FEATURES].set_axis(dates.index)


def anomaly_scores(features: pd.DataFrame, params: dict, seed: int = RANDOM_SEED) -> np.ndarray:
    """Higher means more out of character. Values are comparable across people (0 to 1)."""
    forest = IsolationForest(
        n_estimators=params["n_estimators"],
        max_samples=min(params["max_samples"], len(features)),
        random_state=seed,
    )
    return -forest.fit(features).score_samples(features)


def explain_payments(features: pd.DataFrame, rows: list) -> list[str]:
    """For each row, the feature where that payment sits furthest from the person's typical one."""
    if not rows:
        return []
    spread = features.std(ddof=0).replace(0, np.nan)
    distance = ((features.loc[rows] - features.median()) / spread).abs().fillna(0)
    return [FEATURE_REASONS[str(name)] for name in distance.idxmax(axis=1)]


def _score_user(group: pd.DataFrame, params: dict) -> pd.DataFrame:
    features = payment_features(group["timestamp"], group["amount"], group["merchant_name"], group["merchant_type"])
    spread = features["log_amount"].std(ddof=0) or 1.0
    return pd.DataFrame(
        {
            "label": group["is_unusual"].to_numpy(),
            "forest": anomaly_scores(features, params),
            # Baseline: how large the amount is compared with this person's usual one.
            "amount_rule": ((features["log_amount"] - features["log_amount"].median()) / spread).to_numpy(),
        }
    )


def score_users(frame: pd.DataFrame, params: dict) -> pd.DataFrame:
    groups = [group for _, group in frame.groupby("user_id") if len(group) >= MIN_HISTORY]
    return pd.concat(Parallel(n_jobs=-1)(delayed(_score_user)(group, params) for group in groups), ignore_index=True)


def train_anomaly(frame: pd.DataFrame, out_dir: Path, quick: bool = False, seed: int = RANDOM_SEED, log=print) -> dict:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    tune_frame, eval_frame = user_split(frame, seed=seed)

    tuning = []
    for params in GRID[:1] if quick else GRID:
        scored = score_users(tune_frame, params)
        tuning.append({**params, "pr_auc": float(average_precision_score(scored["label"], scored["forest"])), "roc_auc": float(roc_auc_score(scored["label"], scored["forest"]))})
        log(f"  tuning {params}: PR-AUC {tuning[-1]['pr_auc']:.4f}")
    best = max(tuning, key=lambda r: r["pr_auc"])
    params = {"n_estimators": best["n_estimators"], "max_samples": best["max_samples"]}

    # Flag threshold: the score that about 2% of tuning payments exceed.
    flag_rate = 0.02
    tuned = score_users(tune_frame, params)
    threshold = float(np.quantile(tuned["forest"], 1 - flag_rate))
    rule_threshold = float(np.quantile(tuned["amount_rule"], 1 - flag_rate))

    scored = score_users(eval_frame, params)
    comparison = []
    for name, column, cut in [("Isolation Forest", "forest", threshold), ("Amount-only rule", "amount_rule", rule_threshold)]:
        flagged = scored[column] >= cut
        comparison.append(
            {
                "method": name,
                "roc_auc": float(roc_auc_score(scored["label"], scored[column])),
                "pr_auc": float(average_precision_score(scored["label"], scored[column])),
                "precision": float(precision_score(scored["label"], flagged, zero_division=0)),
                "recall": float(recall_score(scored["label"], flagged, zero_division=0)),
                "flag_rate": float(flagged.mean()),
            }
        )
    metrics = {
        "quick": quick,
        "tuning_users": int(tune_frame["user_id"].nunique()),
        "evaluation_users": int(eval_frame["user_id"].nunique()),
        "evaluation_payments": int(len(scored)),
        "injected_rate": float(scored["label"].mean()),
        "features": FEATURES,
        "tuning": tuning,
        "params": params,
        "threshold": threshold,
        "evaluation": comparison,
    }
    (out_dir / "metrics.json").write_text(json.dumps(metrics, indent=2))
    (out_dir / "settings.json").write_text(json.dumps({"params": params, "threshold": threshold}))
    return metrics
