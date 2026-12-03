"""The locked train/test split and the cross-validation scheme.

Rules this module enforces:
1. The test set is chosen once, stratified on the target, from a fixed seed,
   and its client IDs are saved to ``data/processed/holdout_split.json``.
   Later runs reuse that file, so the test set never changes between experiments.
2. Model selection and tuning use repeated stratified K-fold on the training part only.
3. The test set is scored exactly once, at the end (see ``ml/evaluate.py``).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from sklearn.model_selection import RepeatedStratifiedKFold, train_test_split

from ml.data import PROCESSED_DIR


SPLIT_PATH = PROCESSED_DIR / "holdout_split.json"
TEST_SIZE = 0.20
RANDOM_SEED = 42
CV_FOLDS = 5
CV_REPEATS = 3


@dataclass(frozen=True)
class HoldoutSplit:
    X_train: pd.DataFrame
    X_test: pd.DataFrame
    y_train: pd.Series
    y_test: pd.Series

    @property
    def test_ids(self) -> list[int]:
        return [int(value) for value in self.X_test.index]


def _fingerprint(ids) -> str:
    joined = ",".join(str(int(value)) for value in sorted(ids))
    return hashlib.sha256(joined.encode()).hexdigest()


def make_holdout_split(
    X: pd.DataFrame,
    y: pd.Series,
    test_size: float = TEST_SIZE,
    seed: int = RANDOM_SEED,
) -> HoldoutSplit:
    """Stratified split; X and y must share an index of unique client IDs."""
    if not X.index.equals(y.index):
        raise ValueError("Features and target must share the same index.")
    if not X.index.is_unique:
        raise ValueError("The index must hold unique client IDs.")
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=test_size, stratify=y, random_state=seed
    )
    return HoldoutSplit(X_train, X_test, y_train, y_test)


def save_split(split: HoldoutSplit, path: Path = SPLIT_PATH, seed: int = RANDOM_SEED) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "seed": seed,
        "test_size": len(split.X_test) / (len(split.X_train) + len(split.X_test)),
        "train_rows": len(split.X_train),
        "test_rows": len(split.X_test),
        "test_ids_sha256": _fingerprint(split.test_ids),
        "test_ids": split.test_ids,
    }
    path.write_text(json.dumps(payload))


def apply_saved_split(X: pd.DataFrame, y: pd.Series, path: Path = SPLIT_PATH) -> HoldoutSplit:
    """Rebuild the split from saved test IDs and check nothing has drifted."""
    payload = json.loads(Path(path).read_text())
    test_ids = payload["test_ids"]
    if _fingerprint(test_ids) != payload["test_ids_sha256"]:
        raise ValueError("Saved split file is corrupted: test ID fingerprint does not match.")
    missing = set(test_ids).difference(X.index)
    if missing:
        raise ValueError(f"{len(missing)} saved test IDs are not in the dataset.")
    is_test = X.index.isin(test_ids)
    return HoldoutSplit(X[~is_test], X[is_test], y[~is_test], y[is_test])


def load_or_create_split(X: pd.DataFrame, y: pd.Series, path: Path = SPLIT_PATH) -> HoldoutSplit:
    """Reuse the saved test set when it exists; otherwise create and save it."""
    if Path(path).is_file():
        return apply_saved_split(X, y, path)
    split = make_holdout_split(X, y)
    save_split(split, path)
    return split


def cv_splitter(
    n_splits: int = CV_FOLDS,
    n_repeats: int = CV_REPEATS,
    seed: int = RANDOM_SEED,
) -> RepeatedStratifiedKFold:
    """Cross-validation used for model selection and tuning (training data only)."""
    return RepeatedStratifiedKFold(n_splits=n_splits, n_repeats=n_repeats, random_state=seed)
