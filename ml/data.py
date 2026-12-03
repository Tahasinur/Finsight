"""Download, validate and clean the UCI "Default of Credit Card Clients" dataset.

Source: Yeh, I. (2009). Default of Credit Card Clients [Dataset].
UCI Machine Learning Repository, dataset 350. https://doi.org/10.24432/C55S3H
Licence: Creative Commons Attribution 4.0 International (CC BY 4.0).

The raw zip is downloaded once into ``data/raw/`` and checked against a known
SHA-256 digest. The cleaned table is cached as ``data/processed/credit_default.csv.gz``.
Both folders are git-ignored. If the machine is offline, download the zip in a
browser from ``DATASET_URL`` and place it at ``RAW_ZIP_PATH``.
"""

from __future__ import annotations

import hashlib
import io
import tempfile
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
RAW_ZIP_PATH = RAW_DIR / "default_of_credit_card_clients.zip"
PROCESSED_PATH = PROCESSED_DIR / "credit_default.csv.gz"

DATASET_URL = "https://archive.ics.uci.edu/static/public/350/default+of+credit+card+clients.zip"
DATASET_SHA256 = "56c885f84457f6680f8438f02bfcdac9579323d8a94465ee5f26e32baa727602"
DATASET_ROWS = 30_000

SOURCE = {
    "name": "Default of Credit Card Clients",
    "creator": "I-Cheng Yeh",
    "year": 2009,
    "repository": "UCI Machine Learning Repository (dataset 350)",
    "doi": "10.24432/C55S3H",
    "url": "https://archive.ics.uci.edu/dataset/350/default+of+credit+card+clients",
    "licence": "CC BY 4.0",
}

TARGET = "default"
ID_COLUMN = "client_id"
PAY_STATUS_COLUMNS = [f"PAY_{month}" for month in range(1, 7)]
BILL_COLUMNS = [f"BILL_AMT{month}" for month in range(1, 7)]
PAYMENT_COLUMNS = [f"PAY_AMT{month}" for month in range(1, 7)]
RAW_FEATURE_COLUMNS = [
    "LIMIT_BAL",
    "SEX",
    "EDUCATION",
    "MARRIAGE",
    "AGE",
    *PAY_STATUS_COLUMNS,
    *BILL_COLUMNS,
    *PAYMENT_COLUMNS,
]
CLEAN_COLUMNS = [ID_COLUMN, *RAW_FEATURE_COLUMNS, TARGET]

# Codes outside the documented ranges are folded into the documented "other" code.
EDUCATION_OTHER = 4  # documented: 1 graduate school, 2 university, 3 high school, 4 others
MARRIAGE_OTHER = 3  # documented: 1 married, 2 single, 3 others


class DatasetError(RuntimeError):
    """Raised when the raw dataset is missing, corrupted or has an unexpected shape."""


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def download_raw(
    destination: Path = RAW_ZIP_PATH,
    url: str = DATASET_URL,
    expected_sha256: str = DATASET_SHA256,
    force: bool = False,
    timeout: int = 120,
) -> Path:
    """Download the raw zip once and verify its checksum."""
    destination = Path(destination)
    if destination.is_file() and not force:
        verify_checksum(destination, expected_sha256)
        return destination

    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False, suffix=".part") as temporary:
        temporary_path = Path(temporary.name)
        with urllib.request.urlopen(url, timeout=timeout) as response:  # noqa: S310 - fixed https URL
            for block in iter(lambda: response.read(1 << 20), b""):
                temporary.write(block)
    try:
        verify_checksum(temporary_path, expected_sha256)
    except DatasetError:
        temporary_path.unlink(missing_ok=True)
        raise
    temporary_path.replace(destination)
    return destination


def verify_checksum(path: Path, expected_sha256: str = DATASET_SHA256) -> None:
    actual = sha256_of(path)
    if actual != expected_sha256:
        raise DatasetError(
            f"Checksum mismatch for {path.name}: expected {expected_sha256}, got {actual}. "
            "Delete the file and download it again."
        )


def read_raw_zip(path: Path = RAW_ZIP_PATH) -> pd.DataFrame:
    """Read the Excel sheet inside the UCI zip without extracting it to disk."""
    with zipfile.ZipFile(path) as archive:
        sheets = [name for name in archive.namelist() if name.lower().endswith(".xls")]
        if len(sheets) != 1:
            raise DatasetError(f"Expected one .xls file in {Path(path).name}, found {sheets}.")
        payload = archive.read(sheets[0])
    # The first spreadsheet row holds X1..X23 codes; the second holds the real names.
    return pd.read_excel(io.BytesIO(payload), header=1, engine="calamine")


def clean_credit_frame(raw: pd.DataFrame) -> pd.DataFrame:
    """Rename, validate and tidy the raw UCI table."""
    frame = raw.rename(columns={"ID": ID_COLUMN, "PAY_0": "PAY_1", "default payment next month": TARGET})
    missing = sorted(set(CLEAN_COLUMNS).difference(frame.columns))
    if missing:
        raise DatasetError(f"Dataset is missing expected columns: {', '.join(missing)}")
    frame = frame[CLEAN_COLUMNS].copy()

    if frame.isna().any().any():
        raise DatasetError("Dataset contains missing values; the published file has none.")
    if not frame[ID_COLUMN].is_unique:
        raise DatasetError("Client IDs are not unique.")
    if set(frame[TARGET].unique()) - {0, 1}:
        raise DatasetError("Target must be binary (0 = no default, 1 = default).")
    if (frame["LIMIT_BAL"] <= 0).any():
        raise DatasetError("Credit limits must be positive.")

    frame = frame.astype({column: "int64" for column in CLEAN_COLUMNS})
    frame["EDUCATION"] = frame["EDUCATION"].where(frame["EDUCATION"].isin([1, 2, 3, 4]), EDUCATION_OTHER)
    frame["MARRIAGE"] = frame["MARRIAGE"].where(frame["MARRIAGE"].isin([1, 2, 3]), MARRIAGE_OTHER)
    return frame.sort_values(ID_COLUMN).reset_index(drop=True)


def load_credit_default(refresh: bool = False, download: bool = True) -> pd.DataFrame:
    """Return the cleaned dataset, building the processed cache when needed."""
    if PROCESSED_PATH.is_file() and not refresh:
        frame = pd.read_csv(PROCESSED_PATH)
        if list(frame.columns) == CLEAN_COLUMNS and len(frame) == DATASET_ROWS:
            return frame
    if not RAW_ZIP_PATH.is_file():
        if not download:
            raise DatasetError(
                f"Raw dataset not found at {RAW_ZIP_PATH}. Download it from {DATASET_URL}."
            )
        download_raw()
    else:
        verify_checksum(RAW_ZIP_PATH)

    frame = clean_credit_frame(read_raw_zip(RAW_ZIP_PATH))
    if len(frame) != DATASET_ROWS:
        raise DatasetError(f"Expected {DATASET_ROWS} rows, found {len(frame)}.")
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    frame.to_csv(PROCESSED_PATH, index=False)
    return frame


def describe(frame: pd.DataFrame) -> dict:
    """Small summary used by the EDA notebook and the Model Lab."""
    return {
        "rows": int(len(frame)),
        "features": len(RAW_FEATURE_COLUMNS),
        "default_rate": float(frame[TARGET].mean()),
        "class_counts": {int(key): int(value) for key, value in frame[TARGET].value_counts().sort_index().items()},
        "source": SOURCE,
    }


if __name__ == "__main__":
    data = load_credit_default()
    summary = describe(data)
    print(f"{summary['rows']} rows · {summary['features']} raw features · default rate {summary['default_rate']:.1%}")
    print(f"Cached at {PROCESSED_PATH}")
