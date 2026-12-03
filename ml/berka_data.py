"""Real bank records from the PKDD'99 Financial dataset (the "Berka" dataset).

Source: Berka, P. (2000). Guide to the Financial Data Set. PKDD 2000 Discovery
Challenge. Data: anonymised records of a Czech bank, 1993–1998, hosted by the CTU
Relational Dataset Repository (https://relational.fel.cvut.cz/dataset/Financial).
No licence is stated; the data was released publicly for research, so it is
used for research only and cited wherever results are shown.

The repository serves the data only from a MariaDB server, so it is exported once
by hand (see ``docs/DATASETS.md``) as one CSV per table into ``data/raw/berka/``.
Both the CTU export (ISO dates, comma-separated) and the original 1999 files
(``yymmdd`` dates, semicolon-separated ``.asc``) are accepted.

Two uses:
1. ``account_profiles``: one behaviour profile per account, for Spending Profile clusters.
2. ``loan_dataset``: features from each account's history **before** its loan was
   granted, with the loan's outcome as the label. Using later transactions would
   leak the outcome (an account that went into the red is, by definition, a bad loan).
"""

from __future__ import annotations

import csv
from pathlib import Path

import numpy as np
import pandas as pd

from ml.data import RAW_DIR, DatasetError


BERKA_DIR = RAW_DIR / "berka"
TABLES = ["account", "client", "disp", "trans", "loan", "order", "card", "district"]
REQUIRED_TABLES = ["account", "trans", "loan"]
REQUIRED_COLUMNS = {
    "account": {"account_id", "district_id", "frequency", "date"},
    "trans": {"trans_id", "account_id", "date", "type", "operation", "amount", "balance", "k_symbol"},
    "loan": {"loan_id", "account_id", "date", "amount", "duration", "payments", "status"},
}
EXPECTED_ROWS = {"account": 4_500, "loan": 682}

SOURCE = {
    "name": "PKDD'99 Financial (Berka)",
    "creator": "Petr Berka",
    "year": 1999,
    "citation": "Berka, P. (2000). Guide to the Financial Data Set. PKDD 2000 Discovery Challenge.",
    "url": "https://relational.fel.cvut.cz/dataset/Financial",
    "licence": "Not stated; public research-challenge data",
    "real": True,
}

TRANS_TYPES = {"PRIJEM": "credit", "VYDAJ": "debit", "VYBER": "debit"}
OPERATIONS = {
    "VYBER KARTOU": "card_withdrawal",
    "VKLAD": "cash_deposit",
    "PREVOD Z UCTU": "incoming_transfer",
    "VYBER": "cash_withdrawal",
    "PREVOD NA UCET": "outgoing_transfer",
}
PURPOSES = {
    "POJISTNE": "insurance",
    "SLUZBY": "statement_fee",
    "UROK": "interest",
    "SANKC. UROK": "penalty_interest",
    "SIPO": "household",
    "DUCHOD": "pension",
    "UVER": "loan_payment",
}
FREQUENCIES = {"POPLATEK MESICNE": "monthly", "POPLATEK TYDNE": "weekly", "POPLATEK PO OBRATU": "after_transaction"}
# A and C: repaid or being repaid on time. B and D: unpaid or running in debt.
BAD_LOAN_STATUSES = {"B", "D"}

# Outgoing money is split into these groups for the spending profile.
SPEND_GROUPS = ["household", "insurance", "loan_payment", "card", "cash", "transfer", "fees"]
PROFILE_FEATURES = [
    "months_observed",
    "mean_monthly_inflow",
    "mean_monthly_outflow",
    "outflow_to_inflow",
    "transactions_per_month",
    *[f"share_{group}" for group in SPEND_GROUPS],
    "balance_mean",
    "balance_min",
    "balance_cv",
    "negative_month_share",
    "penalty_interest_count",
    "has_pension_income",
]


def _read_table(path: Path) -> pd.DataFrame:
    with path.open(newline="", encoding="utf-8", errors="replace") as handle:
        sample = handle.read(4096)
    delimiter = csv.Sniffer().sniff(sample, delimiters=",;\t").delimiter
    frame = pd.read_csv(path, sep=delimiter, low_memory=False, na_values=["", "NULL", "null"])
    frame.columns = [str(column).strip().strip('"').lower() for column in frame.columns]
    return frame


def _find_table(directory: Path, name: str) -> Path | None:
    for suffix in (".csv", ".asc", ".tsv", ".txt"):
        candidate = directory / f"{name}{suffix}"
        if candidate.is_file():
            return candidate
    return None


def parse_berka_dates(values: pd.Series) -> pd.Series:
    """Accept ISO dates (CTU export) or the original ``yymmdd`` integers (all 19xx)."""
    text = values.astype("string").str.strip().str.replace(r"\.0$", "", regex=True)
    compact = text.str.fullmatch(r"\d{6}").fillna(False)
    parsed = pd.to_datetime(text.where(~compact), errors="coerce", format="mixed")
    parsed[compact] = pd.to_datetime("19" + text[compact], format="%Y%m%d")
    if parsed.isna().any():
        raise DatasetError(f"{int(parsed.isna().sum())} dates could not be parsed.")
    return parsed


def _clean_text(values: pd.Series) -> pd.Series:
    return values.astype("string").str.strip().str.upper().replace("", pd.NA)


def clean_tables(tables: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Validate, parse dates and translate the Czech codes."""
    for name in REQUIRED_TABLES:
        if name not in tables:
            raise DatasetError(f"Berka table '{name}' is missing.")
        missing = REQUIRED_COLUMNS[name].difference(tables[name].columns)
        if missing:
            raise DatasetError(f"Berka table '{name}' is missing columns: {sorted(missing)}")

    cleaned = {name: frame.copy() for name, frame in tables.items()}
    for name in ("account", "trans", "loan", "card"):
        if name in cleaned:
            date_column = "issued" if name == "card" and "issued" in cleaned[name] else "date"
            if date_column in cleaned[name]:
                cleaned[name][date_column] = parse_berka_dates(cleaned[name][date_column])

    trans = cleaned["trans"]
    raw_type = _clean_text(trans["type"])
    unknown = set(raw_type.dropna()).difference(TRANS_TYPES)
    if unknown:
        raise DatasetError(f"Unknown transaction types: {sorted(unknown)}")
    trans["direction"] = raw_type.map(TRANS_TYPES)
    trans["operation"] = _clean_text(trans["operation"]).map(OPERATIONS)
    trans["purpose"] = _clean_text(trans["k_symbol"]).map(PURPOSES)
    trans["amount"] = trans["amount"].astype(float)
    trans["balance"] = trans["balance"].astype(float)
    cleaned["trans"] = trans.drop(columns=["type", "k_symbol"]).sort_values(["account_id", "date", "trans_id"])

    account = cleaned["account"]
    account["frequency"] = _clean_text(account["frequency"]).map(FREQUENCIES)

    loan = cleaned["loan"]
    loan["status"] = _clean_text(loan["status"])
    if not set(loan["status"]).issubset({"A", "B", "C", "D"}):
        raise DatasetError("Loan status must be one of A, B, C, D.")
    loan["bad"] = loan["status"].isin(BAD_LOAN_STATUSES).astype(int)
    return cleaned


def load_berka(directory: Path = BERKA_DIR, check_sizes: bool = True) -> dict[str, pd.DataFrame]:
    directory = Path(directory)
    tables = {}
    for name in TABLES:
        path = _find_table(directory, name)
        if path is not None:
            tables[name] = _read_table(path)
    missing = [name for name in REQUIRED_TABLES if name not in tables]
    if missing:
        raise DatasetError(
            f"Berka tables {missing} not found in {directory}. "
            "Export them as described in docs/DATASETS.md."
        )
    if check_sizes:
        for name, expected in EXPECTED_ROWS.items():
            if len(tables[name]) != expected:
                raise DatasetError(f"Berka '{name}' has {len(tables[name])} rows; expected {expected}.")
    return clean_tables(tables)


def _spend_group(trans: pd.DataFrame) -> pd.Series:
    """Assign each outgoing transaction to one spending group."""
    group = pd.Series(pd.NA, index=trans.index, dtype="object")
    group[trans["operation"].eq("card_withdrawal")] = "card"
    group[trans["operation"].eq("cash_withdrawal")] = "cash"
    group[trans["operation"].eq("outgoing_transfer")] = "transfer"
    group[trans["purpose"].isin(["statement_fee", "penalty_interest"])] = "fees"
    for purpose in ("household", "insurance", "loan_payment"):
        group[trans["purpose"].eq(purpose)] = purpose
    return group.fillna("transfer")


def account_profiles(trans: pd.DataFrame, cutoff: pd.Series | None = None) -> pd.DataFrame:
    """One row of behaviour features per account.

    ``cutoff`` (account_id → date), when given, keeps only transactions strictly
    before that date — used to build loan features from pre-loan history only.
    """
    frame = trans
    if cutoff is not None:
        limit = frame["account_id"].map(cutoff)
        frame = frame.loc[limit.notna() & (frame["date"] < limit)]
    if frame.empty:
        return pd.DataFrame(columns=PROFILE_FEATURES)

    frame = frame.assign(month=frame["date"].dt.to_period("M"))
    credits = frame["direction"].eq("credit")
    debits = ~credits
    inflow = frame["amount"].where(credits, 0.0)
    outflow = frame["amount"].where(debits, 0.0)
    monthly = (
        frame.assign(inflow=inflow, outflow=outflow)
        .groupby(["account_id", "month"])[["inflow", "outflow"]]
        .sum()
        .assign(net=lambda m: m["inflow"] - m["outflow"])
    )
    by_account = monthly.groupby(level="account_id")
    months = by_account.size()

    spend = frame.loc[debits].assign(group=_spend_group(frame.loc[debits]))
    spend_totals = spend.pivot_table(
        index="account_id", columns="group", values="amount", aggfunc="sum", fill_value=0.0
    ).reindex(columns=SPEND_GROUPS, fill_value=0.0)
    total_spend = spend_totals.sum(axis=1)
    shares = spend_totals.div(total_spend.where(total_spend > 0), axis=0).fillna(0.0)
    shares.columns = [f"share_{group}" for group in SPEND_GROUPS]

    balance = frame.groupby("account_id")["balance"]
    mean_inflow = by_account["inflow"].mean()
    mean_outflow = by_account["outflow"].mean()
    profile = pd.DataFrame(
        {
            "months_observed": months.astype(float),
            "mean_monthly_inflow": mean_inflow,
            "mean_monthly_outflow": mean_outflow,
            "outflow_to_inflow": mean_outflow / mean_inflow.where(mean_inflow > 0),
            "transactions_per_month": frame.groupby("account_id").size() / months,
            "balance_mean": balance.mean(),
            "balance_min": balance.min(),
            "balance_cv": balance.std(ddof=0) / balance.mean().abs().where(lambda v: v > 0),
            "negative_month_share": by_account["net"].apply(lambda net: float((net < 0).mean())),
            "penalty_interest_count": frame["purpose"].eq("penalty_interest").groupby(frame["account_id"]).sum(),
            "has_pension_income": frame["purpose"].eq("pension").groupby(frame["account_id"]).any().astype(int),
        }
    ).join(shares, how="left")
    profile[shares.columns] = profile[shares.columns].fillna(0.0)
    return profile[PROFILE_FEATURES].sort_index()


LOAN_FEATURES = ["loan_amount", "loan_duration", "loan_payment", "payment_to_inflow", "account_age_days", *PROFILE_FEATURES]


def loan_dataset(tables: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, pd.Series]:
    """(X, y) with one row per loan; y = 1 for loans unpaid or in debt (status B or D).

    Account features use only transactions dated before the loan was granted.
    Loans whose account has no earlier transactions keep NaN profile values,
    which the model pipeline imputes from training folds.
    """
    loan = tables["loan"].set_index("loan_id")
    cutoff = loan.set_index("account_id")["date"]
    if not cutoff.index.is_unique:
        raise DatasetError("Each account is expected to hold at most one loan.")
    history = account_profiles(tables["trans"], cutoff=cutoff)
    opened = tables["account"].set_index("account_id")["date"]

    X = pd.DataFrame(index=loan.index)
    X["loan_amount"] = loan["amount"].astype(float)
    X["loan_duration"] = loan["duration"].astype(float)
    X["loan_payment"] = loan["payments"].astype(float)
    X["account_age_days"] = (loan["date"] - loan["account_id"].map(opened)).dt.days.astype(float)
    profile = history.reindex(loan["account_id"].to_numpy())
    profile.index = loan.index
    X = X.join(profile)
    X["payment_to_inflow"] = X["loan_payment"] / X["mean_monthly_inflow"].where(X["mean_monthly_inflow"] > 0)
    return X[LOAN_FEATURES], loan["bad"].rename("bad")


def describe(tables: dict[str, pd.DataFrame]) -> dict:
    loan = tables["loan"]
    return {
        "accounts": int(len(tables["account"])),
        "transactions": int(len(tables["trans"])),
        "loans": int(len(loan)),
        "bad_loans": int(loan["bad"].sum()),
        "period": f"{tables['trans']['date'].min():%Y-%m} to {tables['trans']['date'].max():%Y-%m}",
        "source": SOURCE,
    }


if __name__ == "__main__":
    data = load_berka()
    print(describe(data))
    print(account_profiles(data["trans"]).describe().T.round(2).to_string())
