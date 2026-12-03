"""Tests for the PersonaLedger identity-theft loader (no network)."""

from __future__ import annotations

import pandas as pd
import pytest

from ml.anomaly_data import LEDGER_COLUMNS, clean_identity_theft, sample_users, user_split
from ml.data import DatasetError


def raw_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "timestamp": pd.to_datetime(
                ["2025-01-02 10:00", "2025-01-01 09:00", "2025-01-03 12:00", "2025-01-04 00:00", "2025-01-05 18:00"]
            ),
            "merchant_name": ["Cafe ", "Grocer", "payment thank you", "Jeweller", "Gym"],
            "merchant_type": ["Coffee Shop", "grocery", "payment", "jewelry", "fitness"],
            "card_present_or_not": ["yes", "no", "no", "online", "n/a"],
            "amount": [4.5, 60.0, -200.0, 900.0, 30.0],
            "seq_id": [1, 1, 1, 1, 2],
            "is_fraud": [False, False, None, True, None],
        }
    )


def test_clean_keeps_spending_only_and_normalises_fields():
    out = clean_identity_theft(raw_frame())
    assert list(out.columns) == LEDGER_COLUMNS
    assert "payment thank you" not in set(out["merchant_name"])
    assert (out["amount"] > 0).all()
    assert out.loc[out["user_id"] == 1, "timestamp"].is_monotonic_increasing
    assert out["merchant_type"].tolist()[0] == "grocery"
    assert out.set_index("merchant_name").loc["Cafe", "merchant_type"] == "coffee shop"
    assert out["is_unusual"].tolist() == [False, False, True, False]  # missing label → False
    card = out.set_index("merchant_name")["card_present"]
    assert card["Cafe"] == 1.0 and card["Jeweller"] == 0.0 and pd.isna(card["Gym"])


def test_clean_rejects_missing_columns():
    with pytest.raises(DatasetError, match="is_fraud"):
        clean_identity_theft(raw_frame().drop(columns=["is_fraud"]))


def many_users(n: int = 20) -> pd.DataFrame:
    return pd.DataFrame({"user_id": [u for u in range(n) for _ in range(3)], "amount": 1.0})


def test_sample_users_keeps_whole_users_and_is_deterministic():
    frame = many_users()
    sample = sample_users(frame, 5)
    assert sample["user_id"].nunique() == 5
    assert (sample.groupby("user_id").size() == 3).all()
    assert sample.equals(sample_users(frame, 5))
    assert sample_users(frame, None) is frame


def test_user_split_is_disjoint_by_user():
    tune, evaluate = user_split(many_users(), tune_fraction=0.3)
    assert tune["user_id"].nunique() == 6 and evaluate["user_id"].nunique() == 14
    assert set(tune["user_id"]).isdisjoint(evaluate["user_id"])
