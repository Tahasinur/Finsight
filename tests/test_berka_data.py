"""Tests for the Berka loader and features, on a tiny hand-made bank (no real data needed)."""

from __future__ import annotations

import pandas as pd
import pytest

from ml.berka_data import (
    LOAN_FEATURES,
    PROFILE_FEATURES,
    account_profiles,
    clean_tables,
    load_berka,
    loan_dataset,
    parse_berka_dates,
)
from ml.data import DatasetError


def raw_tables() -> dict[str, pd.DataFrame]:
    """Two accounts. Account 1 is healthy; account 2 goes negative only after its loan."""
    trans_rows = [
        # trans_id, account_id, date, type, operation, amount, balance, k_symbol
        (1, 1, "930105", "PRIJEM", "VKLAD", 1000, 1000, None),
        (2, 1, "930110", "VYDAJ", "PREVOD NA UCET", 200, 800, "SIPO"),
        (3, 1, "930120", "VYDAJ", "VYBER KARTOU", 100, 700, None),
        (4, 1, "930205", "PRIJEM", "VKLAD", 1000, 1700, None),
        (5, 1, "930210", "VYDAJ", "PREVOD NA UCET", 200, 1500, "SIPO"),
        (6, 1, "930228", "VYDAJ", "VYBER", 500, 1000, None),
        (7, 2, "930301", "PRIJEM", "PREVOD Z UCTU", 600, 600, "DUCHOD"),
        (8, 2, "930315", "VYDAJ", "PREVOD NA UCET", 100, 500, "POJISTNE"),
        # After account 2's loan (granted 1993-04-01): heavy losses and a penalty.
        (9, 2, "930410", "VYBER", "VYBER", 5000, -4500, None),
        (10, 2, "930430", "VYDAJ", None, 50, -4550, "SANKC. UROK"),
    ]
    trans = pd.DataFrame(
        trans_rows,
        columns=["trans_id", "account_id", "date", "type", "operation", "amount", "balance", "k_symbol"],
    )
    account = pd.DataFrame(
        {"account_id": [1, 2], "district_id": [1, 1], "frequency": ["POPLATEK MESICNE", "POPLATEK TYDNE"], "date": ["930101", "930201"]}
    )
    loan = pd.DataFrame(
        {
            "loan_id": [10, 20],
            "account_id": [1, 2],
            "date": ["930301", "930401"],
            "amount": [12000, 24000],
            "duration": [12, 24],
            "payments": [1000, 1000],
            "status": ["A", "D"],
        }
    )
    return {"trans": trans, "account": account, "loan": loan}


@pytest.fixture
def tables():
    return clean_tables(raw_tables())


def test_dates_accept_both_formats():
    parsed = parse_berka_dates(pd.Series(["930105", "1997-12-31", 981231]))
    assert parsed.tolist() == [pd.Timestamp("1993-01-05"), pd.Timestamp("1997-12-31"), pd.Timestamp("1998-12-31")]


def test_codes_are_translated(tables):
    trans = tables["trans"].set_index("trans_id")
    assert trans.loc[1, "direction"] == "credit" and trans.loc[2, "direction"] == "debit"
    assert trans.loc[9, "direction"] == "debit"  # VYBER is a withdrawal too
    assert trans.loc[2, "purpose"] == "household" and trans.loc[7, "purpose"] == "pension"
    assert trans.loc[3, "operation"] == "card_withdrawal"
    assert tables["account"]["frequency"].tolist() == ["monthly", "weekly"]
    assert tables["loan"]["bad"].tolist() == [0, 1]


def test_missing_table_or_column_is_reported():
    broken = raw_tables()
    del broken["loan"]
    with pytest.raises(DatasetError, match="loan"):
        clean_tables(broken)
    broken = raw_tables()
    broken["trans"] = broken["trans"].drop(columns=["balance"])
    with pytest.raises(DatasetError, match="balance"):
        clean_tables(broken)


def test_unknown_transaction_type_raises():
    broken = raw_tables()
    broken["trans"].loc[0, "type"] = "XYZ"
    with pytest.raises(DatasetError, match="XYZ"):
        clean_tables(broken)


def test_profile_values_for_a_hand_checked_account(tables):
    profile = account_profiles(tables["trans"]).loc[1]
    assert list(account_profiles(tables["trans"]).columns) == PROFILE_FEATURES
    assert profile["months_observed"] == 2
    assert profile["mean_monthly_inflow"] == pytest.approx(1000)
    assert profile["mean_monthly_outflow"] == pytest.approx(500)  # (300 + 700) / 2
    assert profile["share_household"] == pytest.approx(0.4)
    assert profile["share_card"] == pytest.approx(0.1)
    assert profile["share_cash"] == pytest.approx(0.5)
    assert profile["negative_month_share"] == 0
    assert profile["has_pension_income"] == 0


def test_loan_features_use_only_pre_loan_history(tables):
    X, y = loan_dataset(tables)
    assert list(X.columns) == LOAN_FEATURES
    assert y.to_dict() == {10: 0, 20: 1}
    account_two = X.loc[20]
    # Only March 1993 counts: the April losses and penalty happened after the loan.
    assert account_two["balance_min"] == pytest.approx(500)
    assert account_two["penalty_interest_count"] == 0
    assert account_two["share_insurance"] == pytest.approx(1.0)
    assert account_two["has_pension_income"] == 1
    assert account_two["payment_to_inflow"] == pytest.approx(1000 / 600)
    assert account_two["account_age_days"] == 59

    # Changing anything after the loan date must not change the features.
    altered = raw_tables()
    altered["trans"].loc[altered["trans"]["trans_id"] == 9, ["amount", "balance"]] = [99999, -99999]
    X_altered, _ = loan_dataset(clean_tables(altered))
    pd.testing.assert_frame_equal(X, X_altered)


def test_load_berka_reads_csv_exports(tmp_path):
    for name, frame in raw_tables().items():
        frame.to_csv(tmp_path / f"{name}.csv", index=False)
    loaded = load_berka(tmp_path, check_sizes=False)
    assert len(loaded["trans"]) == 10
    with pytest.raises(DatasetError, match="rows"):
        load_berka(tmp_path, check_sizes=True)


def test_load_berka_reads_semicolon_asc_files(tmp_path):
    for name, frame in raw_tables().items():
        frame.to_csv(tmp_path / f"{name}.asc", index=False, sep=";")
    assert len(load_berka(tmp_path, check_sizes=False)["loan"]) == 2


def test_missing_export_explains_what_to_do(tmp_path):
    with pytest.raises(DatasetError, match="docs/DATASETS.md"):
        load_berka(tmp_path)
