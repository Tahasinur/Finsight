"""Feature engineering for the credit-default dataset.

Every feature here is computed from one client's own row, with fixed formulas
and no statistics learned from other rows. That makes this step safe to run
before the train/test split: it cannot leak information between clients.
Anything that learns from data (imputation, clipping bounds, scaling,
encoding) lives in ``ml/preprocessing.py`` and is fitted on training folds only.

Months in the raw data run from 1 (most recent, September 2005) to 6 (April 2005).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ml.data import BILL_COLUMNS, ID_COLUMN, PAY_STATUS_COLUMNS, PAYMENT_COLUMNS, TARGET


# Excluded on purpose. SEX and MARRIAGE are protected attributes: a risk score
# that changes with them would be unfair, so the models never see them.
EXCLUDED_COLUMNS = ["SEX", "MARRIAGE"]

RAW_NUMERIC_FEATURES = ["LIMIT_BAL", "AGE", *PAY_STATUS_COLUMNS]
MONEY_FEATURES = [*BILL_COLUMNS, *PAYMENT_COLUMNS]
CATEGORICAL_FEATURES = ["EDUCATION"]
ENGINEERED_FEATURES = [
    "utilization_latest",
    "utilization_mean",
    "utilization_max",
    "payment_ratio",
    "bill_trend",
    "late_payment_count",
    "max_delay_months",
    "months_paid_in_full",
    "avg_spend_ratio",
    "zero_balance_flag",
]
NUMERIC_FEATURES = [*RAW_NUMERIC_FEATURES, *ENGINEERED_FEATURES]
MODEL_FEATURES = [*NUMERIC_FEATURES, *MONEY_FEATURES, *CATEGORICAL_FEATURES]

# Discrete columns (repayment status codes, counts, flags) are scaled but never
# clipped; clipping would merge rare but meaningful values such as long delays.
DISCRETE_FEATURES = [
    *PAY_STATUS_COLUMNS,
    "late_payment_count",
    "max_delay_months",
    "months_paid_in_full",
    "zero_balance_flag",
]
CONTINUOUS_FEATURES = [column for column in NUMERIC_FEATURES if column not in DISCRETE_FEATURES]

# Columns that describe a person's behaviour, used for segmentation (clustering).
BEHAVIOUR_FEATURES = [
    "utilization_mean",
    "payment_ratio",
    "bill_trend",
    "late_payment_count",
    "months_paid_in_full",
    "avg_spend_ratio",
]


def add_engineered_features(frame: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of ``frame`` with the engineered columns appended."""
    out = frame.copy()
    limit = out["LIMIT_BAL"].astype(float)
    bills = out[BILL_COLUMNS].astype(float)
    payments = out[PAYMENT_COLUMNS].astype(float)
    status = out[PAY_STATUS_COLUMNS].astype(float)

    utilization = bills.div(limit, axis=0)
    out["utilization_latest"] = utilization["BILL_AMT1"]
    out["utilization_mean"] = utilization.mean(axis=1)
    out["utilization_max"] = utilization.max(axis=1)

    # Share of what was billed that was actually paid back; capped at 2 so a
    # few overpayments do not dominate. With nothing billed, treat as paid in full.
    billed = bills.clip(lower=0).sum(axis=1)
    paid = payments.sum(axis=1)
    out["payment_ratio"] = np.where(billed > 0, np.minimum(paid / billed.where(billed > 0, 1.0), 2.0), 1.0)

    # Least-squares slope of the bill over six months (oldest → newest),
    # expressed as a share of the credit limit per month.
    months = np.arange(6, dtype=float)
    centred = months - months.mean()
    oldest_to_newest = bills[list(reversed(BILL_COLUMNS))].to_numpy()
    slope = (oldest_to_newest * centred).sum(axis=1) / (centred**2).sum()
    out["bill_trend"] = slope / limit.to_numpy()

    out["late_payment_count"] = (status >= 1).sum(axis=1)
    out["max_delay_months"] = status.clip(lower=0).max(axis=1)
    out["months_paid_in_full"] = (status == -1).sum(axis=1)

    # New spending in month i ≈ bill(i) − bill(i+1) + payment made in month i.
    # Estimated for months 1–5; negative estimates (refunds) count as zero.
    spend = pd.DataFrame(
        {
            f"spend_{month}": (
                bills[f"BILL_AMT{month}"] - bills[f"BILL_AMT{month + 1}"] + payments[f"PAY_AMT{month}"]
            ).clip(lower=0)
            for month in range(1, 6)
        }
    )
    out["avg_spend_ratio"] = spend.mean(axis=1) / limit

    out["zero_balance_flag"] = (bills["BILL_AMT1"] <= 0).astype(int)
    return out


def split_features_target(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    """Engineer features and return (X, y) with protected and ID columns removed."""
    engineered = add_engineered_features(frame)
    features = engineered[MODEL_FEATURES].copy()
    features.index = engineered[ID_COLUMN].to_numpy()
    target = engineered[TARGET].copy()
    target.index = features.index
    return features, target
