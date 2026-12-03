"""Labelled data for scoring the Unusual Transaction Flag.

Source: Yuan et al. (2026), "PersonaLedger: Generating Realistic Financial
Transactions with Persona Conditioned LLMs and Rule Grounded Feedback",
arXiv:2601.03149. Hugging Face ``capitalone/PersonaLedger``, CC BY 4.0.
Fully synthetic: no real customers.

Only the identity-theft benchmark (3-month windows, test file) is used. Each
user's three months of card activity has one day of another simulated user's
purchases mixed in, marked ``is_fraud``. The anomaly model is unsupervised: it
never sees these labels while fitting. They are used only to measure how many
injected transactions it flags (precision, recall, PR-AUC).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ml.data import RAW_DIR, DatasetError, download_raw
from ml.splits import RANDOM_SEED


IDENTITY_THEFT_PATH = RAW_DIR / "personaledger_identity_theft_3months_test.parquet"
IDENTITY_THEFT_URL = (
    "https://huggingface.co/datasets/capitalone/PersonaLedger/resolve/main/identity_theft_3months/test.parquet"
)
IDENTITY_THEFT_SHA256 = "88a8148a49c40261c2e6b8e58f1d9ccbecca076ef31d395b7549023ee99e3b75"

SOURCE = {
    "name": "PersonaLedger (identity-theft benchmark, 3 months)",
    "creator": "Yuan et al., Capital One Research",
    "year": 2026,
    "arxiv": "2601.03149",
    "url": "https://huggingface.co/datasets/capitalone/PersonaLedger",
    "licence": "CC BY 4.0",
    "real": False,
}

RAW_COLUMNS = ["timestamp", "merchant_name", "merchant_type", "card_present_or_not", "amount", "seq_id", "is_fraud"]
LEDGER_COLUMNS = ["user_id", "timestamp", "merchant_name", "merchant_type", "card_present", "amount", "is_unusual"]
_CARD_PRESENT = {"yes": 1.0, "no": 0.0, "online": 0.0, "phone": 0.0}


def clean_identity_theft(raw: pd.DataFrame) -> pd.DataFrame:
    """Keep card spending only, with tidy names and a boolean label.

    Card repayments ("payment thank you", negative amounts) are not purchases and
    are removed. Users with no injected day have a missing label: treated as False.
    """
    missing = set(RAW_COLUMNS).difference(raw.columns)
    if missing:
        raise DatasetError(f"PersonaLedger file is missing columns: {sorted(missing)}")
    merchant_type = raw["merchant_type"].astype("string").str.strip().str.lower()
    spending = (raw["amount"] > 0) & merchant_type.ne("payment")
    frame = raw.loc[spending]
    out = pd.DataFrame(
        {
            "user_id": frame["seq_id"].astype("int64"),
            "timestamp": pd.to_datetime(frame["timestamp"]),
            "merchant_name": frame["merchant_name"].astype("string").str.strip(),
            "merchant_type": merchant_type[spending],
            "card_present": (
                frame["card_present_or_not"].astype("string").str.strip().str.lower().map(_CARD_PRESENT)
            ),
            "amount": frame["amount"].astype(float),
            "is_unusual": frame["is_fraud"].astype("boolean").fillna(False).astype(bool),
        }
    )
    return out.sort_values(["user_id", "timestamp"], kind="stable").reset_index(drop=True)[LEDGER_COLUMNS]


def sample_users(frame: pd.DataFrame, n_users: int | None, seed: int = RANDOM_SEED) -> pd.DataFrame:
    """A fixed random subset of whole users (all of each chosen user's rows)."""
    users = np.sort(frame["user_id"].unique())
    if n_users is None or n_users >= len(users):
        return frame
    chosen = np.random.default_rng(seed).choice(users, size=n_users, replace=False)
    return frame.loc[frame["user_id"].isin(chosen)].reset_index(drop=True)


def user_split(
    frame: pd.DataFrame, tune_fraction: float = 0.3, seed: int = RANDOM_SEED
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split by user into a tuning set (choose settings) and an evaluation set (report scores)."""
    users = np.sort(frame["user_id"].unique())
    shuffled = np.random.default_rng(seed).permutation(users)
    tune_users = set(shuffled[: int(round(len(users) * tune_fraction))])
    is_tune = frame["user_id"].isin(tune_users)
    return frame.loc[is_tune].reset_index(drop=True), frame.loc[~is_tune].reset_index(drop=True)


def load_identity_theft(n_users: int | None = 5_000, download: bool = True) -> pd.DataFrame:
    """Load card spending for ``n_users`` simulated users (all ~34,500 if None)."""
    if not IDENTITY_THEFT_PATH.is_file() and not download:
        raise DatasetError(f"Missing {IDENTITY_THEFT_PATH}. Download it from {IDENTITY_THEFT_URL}.")
    download_raw(IDENTITY_THEFT_PATH, IDENTITY_THEFT_URL, IDENTITY_THEFT_SHA256, timeout=300)
    raw = pd.read_parquet(IDENTITY_THEFT_PATH, columns=RAW_COLUMNS)
    return sample_users(clean_identity_theft(raw), n_users)


def describe(frame: pd.DataFrame) -> dict:
    per_user = frame.groupby("user_id").size()
    return {
        "users": int(frame["user_id"].nunique()),
        "transactions": int(len(frame)),
        "unusual_rate": float(frame["is_unusual"].mean()) if len(frame) else 0.0,
        "median_transactions_per_user": float(per_user.median()) if len(per_user) else 0.0,
        "source": SOURCE,
    }


if __name__ == "__main__":
    data = load_identity_theft()
    print(describe(data))
