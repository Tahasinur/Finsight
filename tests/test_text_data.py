"""Tests for the categorization datasets (no network: small hand-made frames)."""

from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd
import pytest

from ml.data import DatasetError
from ml.text_data import (
    CATEGORIES,
    MONEYDATA_LABEL_MAP,
    SYNTHETIC_LABEL_MAP,
    clean_moneydata,
    clean_synthetic,
    coverage_report,
    grouped_split,
    labelled_only,
    merchant_key,
    parse_uk_dates,
)


def test_label_maps_only_target_the_shared_categories():
    assert set(SYNTHETIC_LABEL_MAP.values()) <= set(CATEGORIES)
    assert set(MONEYDATA_LABEL_MAP.values()) <= set(CATEGORIES)


def test_clean_synthetic_maps_labels_and_drops_transfers():
    raw = pd.DataFrame(
        {
            "description": ["[debit] SAFEWAY #1197", "[debit] ZELLE TO BOB", "[credit] ACME PAYROLL", None],
            "category": ["Groceries", "Transfer", "Income", "Rent"],
        }
    )
    out = clean_synthetic(raw)
    assert out["category"].tolist() == ["Food", "Salary"]
    assert list(out.columns) == ["text", "category"]


def test_clean_synthetic_rejects_unknown_labels():
    with pytest.raises(DatasetError):
        clean_synthetic(pd.DataFrame({"description": ["x"], "category": ["Crypto"]}))


def test_uk_dates_swap_excel_converted_cells_back():
    values = pd.Series(["25/07/2022", dt.datetime(2022, 12, 7), dt.datetime(2015, 8, 3)])
    parsed = parse_uk_dates(values)
    assert parsed.tolist() == [pd.Timestamp("2022-07-25"), pd.Timestamp("2022-07-12"), pd.Timestamp("2015-03-08")]


def moneydata_raw() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Transaction Number": [1, 2, 3, 4],
            "Transaction Date": ["25/07/2022", dt.datetime(2022, 12, 7), "13/06/2022", "13/06/2022"],
            "Transaction Type": ["DEB", "BGC", "BP", "DEB"],
            "Transaction Description": ["LIDL GB  NOTTINGHA", "UNIV OF NOTTINGHAM", "SAVE THE CHANGE", "UBER   *TRIP"],
            "Debit Amount": [15.02, np.nan, 3.11, 9.5],
            "Credit Amount": [np.nan, 2100.0, np.nan, np.nan],
            "Balance": [500.0, 515.0, 0.0, 0.0],
            "Category": ["Groceries ", "Paycheck", "Savings", "Travel"],
        }
    )


def test_clean_moneydata_builds_training_style_text_and_types():
    out = clean_moneydata(moneydata_raw())
    assert out["date"].is_monotonic_increasing
    by_description = out.set_index("description")
    assert by_description.loc["UNIV OF NOTTINGHAM", "text"] == "[credit] UNIV OF NOTTINGHAM"
    assert by_description.loc["UNIV OF NOTTINGHAM", "type"] == "income"
    assert by_description.loc["UNIV OF NOTTINGHAM", "category"] == "Salary"
    assert by_description.loc["LIDL GB  NOTTINGHA", "text"].startswith("[debit] ")
    assert by_description.loc["LIDL GB  NOTTINGHA", "category"] == "Food"  # label had a trailing space
    assert by_description.loc["UBER   *TRIP", "category"] == "Transportation"
    assert pd.isna(by_description.loc["SAVE THE CHANGE", "category"])
    assert by_description.loc["LIDL GB  NOTTINGHA", "amount"] == pytest.approx(15.02)


def test_coverage_report_counts_dropped_labels():
    out = clean_moneydata(moneydata_raw())
    report = coverage_report(out)
    assert report["rows"] == 4 and report["labelled_rows"] == 3
    assert report["dropped_labels"] == {"Savings": 1}
    assert len(labelled_only(out)) == 3


@pytest.mark.parametrize(
    ("text", "key"),
    [
        ("[debit] SAFEWAY #1197", "safeway"),
        ("[debit] safeway 0042 OAKLAND", "safeway oakland"),
        ("[debit] PAYPAL INST XFER STARBUCKS WEB ID: PAYPALSI74", "starbucks"),
        ("[debit] PYPL *VARSITY TUTORS", "varsity tutors"),
        ("[debit] Withdrawal from STUBHUB", "stubhub"),
        ("[credit] ORIG CO NAME:BLUE SKY VENTURES CO ENTRY DESCR:PAYROLL SEC:PPD", "blue sky"),
        ("[debit] 12345", "<none>"),
    ],
)
def test_merchant_key(text, key):
    assert merchant_key(text) == key


def test_grouped_split_never_shares_a_merchant():
    rng = np.random.default_rng(0)
    merchants = [f"MERCHANT{chr(65 + i)} STORE" for i in range(26)]
    rows = [
        {"text": f"[debit] {merchant} #{rng.integers(1000, 9999)}", "category": CATEGORIES[i % 5]}
        for i, merchant in enumerate(merchants)
        for _ in range(10)
    ]
    frame = pd.DataFrame(rows)
    train, test = grouped_split(frame, test_size=0.25)
    assert len(train) + len(test) == len(frame)
    assert set(train["text"].map(merchant_key)).isdisjoint(test["text"].map(merchant_key))
    again_train, _ = grouped_split(frame, test_size=0.25)
    assert again_train["text"].tolist() == train["text"].tolist()
