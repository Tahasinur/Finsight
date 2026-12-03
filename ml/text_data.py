"""Labelled transaction descriptions for Smart Categorization.

Two sources, used for different jobs:

* **Training (synthetic):** DoDataThings, "US Bank Transaction Categories v2"
  (Hugging Face, MIT licence). 68,000 descriptions written in real US bank-statement
  formats with real merchant names, but the transactions themselves are generated.
* **Testing (real):** Firat, Vytla, Vasudeva, Jiang & Laramee (2023), "MoneyVis: Open
  Bank Transaction Data for Visualization and Beyond", EuroVis Short Papers,
  https://doi.org/10.2312/evs.20231052. Mendeley Data dnxtg6n4rv, CC BY 4.0.
  About 6,500 real, anonymised transactions from one UK retail customer (2015–2022),
  labelled by hand.

The two sets use different labels, so both are mapped onto ``CATEGORIES``, which
extends the app's own expense categories (``utils/data_loader.py``) with the few
groups both sources share. Labels with no counterpart (transfers, savings, cash,
people's names) are dropped and reported as lost coverage, never guessed.
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit

from ml.data import RAW_DIR, DatasetError, download_raw
from ml.splits import RANDOM_SEED


SYNTHETIC_PATH = RAW_DIR / "us_bank_transaction_categories_v2.csv"
SYNTHETIC_URL = (
    "https://huggingface.co/datasets/DoDataThings/us-bank-transaction-categories-v2/"
    "resolve/main/transactions-synthetic.csv"
)
SYNTHETIC_SHA256 = "0424aed6e76f74a5b3b1ff61ccec43bc321622e6806da353b910b3b2c8108f6e"
SYNTHETIC_ROWS = 68_000

MONEYDATA_PATH = RAW_DIR / "moneydata_open_bank_transactions.xlsx"
MONEYDATA_URL = (
    "https://data.mendeley.com/public-files/datasets/dnxtg6n4rv/files/"
    "36b3d359-2491-4282-850f-3f03e00fbfe3/file_downloaded"
)
MONEYDATA_SHA256 = "716eaf9ad4a3cf60dc9c9c8a20ed9a917c545a1b5f139f40ed91d2104faa3ff7"

SOURCES = {
    "synthetic": {
        "name": "US Bank Transaction Categories v2",
        "creator": "DoDataThings",
        "url": "https://huggingface.co/datasets/DoDataThings/us-bank-transaction-categories-v2",
        "licence": "MIT",
        "real": False,
    },
    "moneydata": {
        "name": "MoneyData: Open Bank Transaction Data",
        "creator": "Firat, Vytla, Vasudeva, Jiang & Laramee",
        "year": 2023,
        "doi": "10.2312/evs.20231052",
        "url": "https://data.mendeley.com/datasets/dnxtg6n4rv",
        "licence": "CC BY 4.0",
        "real": True,
    },
}

# The categorizer's label set: the app's expense categories plus Shopping, Travel,
# "Insurance & Fees", and Salary for income.
CATEGORIES = [
    "Housing",
    "Food",
    "Transportation",
    "Travel",
    "Entertainment",
    "Health",
    "Education",
    "Shopping",
    "Insurance & Fees",
    "Salary",
]

SYNTHETIC_LABEL_MAP = {
    "Rent": "Housing",
    "Mortgage": "Housing",
    "Utilities": "Housing",
    "Groceries": "Food",
    "Restaurants": "Food",
    "Transportation": "Transportation",
    "Travel": "Travel",
    "Entertainment": "Entertainment",
    "Subscription": "Entertainment",
    "Healthcare": "Health",
    "Personal Care": "Health",
    "Education": "Education",
    "Shopping": "Shopping",
    "Insurance": "Insurance & Fees",
    "Fees": "Insurance & Fees",
    "Income": "Salary",
    # "Transfer" has no spending meaning and is dropped.
}

MONEYDATA_LABEL_MAP = {
    "Bills": "Housing",  # gas, electricity, council tax, water (per the dataset's own notes)
    "Mortgage": "Housing",
    "Rent": "Housing",
    "Home Improvement": "Housing",
    "Services/Home Improvement": "Housing",
    "Groceries": "Food",
    "Food Shopping": "Food",
    "Dine Out": "Food",
    "Travel": "Transportation",  # in this data: Uber, trains, taxis
    "Hotels": "Travel",
    "Entertainment": "Entertainment",
    "Health": "Health",
    "Fitness": "Health",
    "Amazon": "Shopping",
    "Other Shopping": "Shopping",
    "Clothes": "Shopping",
    "Insurance": "Insurance & Fees",
    "Paycheck": "Salary",
    # Dropped: Savings, Cash, Others, Supplementary Income, Investment, Interest,
    # Services (mostly payments to named people) and one-off labels.
}

TEXT_COLUMNS = ["text", "category"]


def clean_synthetic(raw: pd.DataFrame) -> pd.DataFrame:
    missing = {"description", "category"}.difference(raw.columns)
    if missing:
        raise DatasetError(f"Synthetic categories file is missing columns: {sorted(missing)}")
    frame = raw.dropna(subset=["description", "category"])
    unknown = set(frame["category"]).difference(SYNTHETIC_LABEL_MAP).difference({"Transfer"})
    if unknown:
        raise DatasetError(f"Unexpected synthetic categories: {sorted(unknown)}")
    mapped = frame.assign(category=frame["category"].map(SYNTHETIC_LABEL_MAP)).dropna(subset=["category"])
    return pd.DataFrame(
        {"text": mapped["description"].astype(str).str.strip(), "category": mapped["category"]}
    ).reset_index(drop=True)


def parse_uk_dates(values: pd.Series) -> pd.Series:
    """Parse the sheet's dd/mm/yyyy dates.

    Excel auto-converted every date whose day was 12 or less into a real date,
    reading it as mm/dd. Those cells come back as datetimes with day and month
    swapped, so they are swapped back; the rest are dd/mm/yyyy strings.
    """

    def parse(value):
        if isinstance(value, str):
            return pd.to_datetime(value.strip(), format="%d/%m/%Y")
        stamp = pd.Timestamp(value)
        return pd.Timestamp(year=stamp.year, month=stamp.day, day=stamp.month)

    return pd.to_datetime(values.map(parse))


def clean_moneydata(raw: pd.DataFrame) -> pd.DataFrame:
    """Return the real ledger with a ``text`` column in the same format as the training set.

    The synthetic descriptions carry a ``[debit]``/``[credit]`` prefix, so the same
    prefix is built here from which amount column is filled in.
    """
    expected = {"Transaction Date", "Transaction Description", "Debit Amount", "Credit Amount", "Category"}
    missing = expected.difference(raw.columns)
    if missing:
        raise DatasetError(f"MoneyData sheet is missing columns: {sorted(missing)}")
    frame = raw.dropna(subset=["Transaction Description"]).copy()
    label = frame["Category"].astype("string").str.strip()
    is_credit = frame["Credit Amount"].notna() & frame["Debit Amount"].isna()
    description = frame["Transaction Description"].astype(str).str.strip()
    out = pd.DataFrame(
        {
            "date": parse_uk_dates(frame["Transaction Date"]),
            "description": description,
            "text": np.where(is_credit, "[credit] ", "[debit] ") + description.to_numpy(dtype=object),
            "type": np.where(is_credit, "income", "expense"),
            "amount": frame["Credit Amount"].where(is_credit, frame["Debit Amount"]).astype(float),
            "original_category": label,
            "category": label.map(MONEYDATA_LABEL_MAP),
        }
    )
    return out.sort_values("date", kind="stable").reset_index(drop=True)


def load_synthetic(download: bool = True) -> pd.DataFrame:
    if not SYNTHETIC_PATH.is_file() and not download:
        raise DatasetError(f"Missing {SYNTHETIC_PATH}. Download it from {SYNTHETIC_URL}.")
    download_raw(SYNTHETIC_PATH, SYNTHETIC_URL, SYNTHETIC_SHA256)
    raw = pd.read_csv(SYNTHETIC_PATH)
    if len(raw) != SYNTHETIC_ROWS:
        raise DatasetError(f"Expected {SYNTHETIC_ROWS} synthetic rows, found {len(raw)}.")
    return clean_synthetic(raw)


def load_moneydata(download: bool = True) -> pd.DataFrame:
    """All real transactions; ``category`` is NaN where the label has no counterpart."""
    if not MONEYDATA_PATH.is_file() and not download:
        raise DatasetError(f"Missing {MONEYDATA_PATH}. Download it from {MONEYDATA_URL}.")
    download_raw(MONEYDATA_PATH, MONEYDATA_URL, MONEYDATA_SHA256)
    raw = pd.read_excel(MONEYDATA_PATH, sheet_name=0, engine="calamine")
    return clean_moneydata(raw)


def labelled_only(frame: pd.DataFrame) -> pd.DataFrame:
    return frame.dropna(subset=["category"]).reset_index(drop=True)


_PREFIX = re.compile(r"^\[(debit|credit)\]\s*", re.IGNORECASE)
_NON_LETTERS = re.compile(r"[^a-z ]+")
# Payment-processor and bank wrappers around the real merchant name. Without
# removing them, thousands of unrelated merchants would share one "merchant" key.
_WRAPPERS = re.compile(
    r"preapproved payment( bill user payment)?:?|express checkout payment:?|paypal inst xfer|"
    r"web id:.*$|preauthorized (withdrawal|deposit) (to|from)|withdrawal from|"
    r"orig co name:|co entry descr:.*$|zelle payment (to|from)|^(pp|pypl|paypal|sq|tst|clv) ?\*",
    re.IGNORECASE,
)


def merchant_key(text: str, tokens: int = 2) -> str:
    """A rough merchant identity: the first letter-only words, lower-cased.

    ``"[debit] SAFEWAY #1197"`` and ``"[debit] safeway 0042"`` share the key ``"safeway"``,
    so grouping by it keeps one merchant entirely on one side of a split.
    """
    stripped = _WRAPPERS.sub(" ", _PREFIX.sub("", str(text)).strip()).strip()
    words = _NON_LETTERS.sub(" ", stripped.lower()).split()
    words = [word for word in words if len(word) > 1]
    return " ".join(words[:tokens]) or "<none>"


def grouped_split(
    frame: pd.DataFrame, test_size: float = 0.2, seed: int = RANDOM_SEED
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Train/test split where no merchant appears on both sides.

    A random split would put near-identical strings from the same merchant in both
    halves and reward memorising merchant names rather than learning the task.
    """
    groups = frame["text"].map(merchant_key)
    splitter = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=seed)
    train_idx, test_idx = next(splitter.split(frame, frame["category"], groups))
    return frame.iloc[train_idx].reset_index(drop=True), frame.iloc[test_idx].reset_index(drop=True)


def coverage_report(moneydata: pd.DataFrame) -> dict:
    """How much of the real ledger the shared label set can score."""
    labelled = moneydata["category"].notna()
    return {
        "rows": int(len(moneydata)),
        "labelled_rows": int(labelled.sum()),
        "coverage": float(labelled.mean()) if len(moneydata) else 0.0,
        "unique_labelled_descriptions": int(moneydata.loc[labelled, "description"].nunique()),
        "dropped_labels": moneydata.loc[~labelled, "original_category"].fillna("<blank>").value_counts().to_dict(),
    }


if __name__ == "__main__":
    synthetic = load_synthetic()
    real = load_moneydata()
    print(f"Synthetic training rows: {len(synthetic)}")
    print(synthetic["category"].value_counts().to_string())
    report = coverage_report(real)
    print(f"Real rows: {report['rows']} · scorable {report['labelled_rows']} ({report['coverage']:.0%})")
    print(labelled_only(real)["category"].value_counts().to_string())
