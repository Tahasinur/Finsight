"""Phase A tests: data checks, feature formulas, the locked split and leakage safety.

All tests use small synthetic frames with the real schema, so they need no network.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import cross_val_score

from ml.data import (
    BILL_COLUMNS,
    CLEAN_COLUMNS,
    ID_COLUMN,
    PAY_STATUS_COLUMNS,
    PAYMENT_COLUMNS,
    TARGET,
    DatasetError,
    clean_credit_frame,
    verify_checksum,
)
from ml.features import EXCLUDED_COLUMNS, MODEL_FEATURES, add_engineered_features, split_features_target
from ml.preprocessing import IQRClipper, as_frame, build_preprocessor, make_model_pipeline
from ml.splits import apply_saved_split, cv_splitter, make_holdout_split, save_split


def synthetic_clean_frame(rows: int = 600, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    frame = pd.DataFrame(
        {
            ID_COLUMN: np.arange(1, rows + 1),
            "LIMIT_BAL": rng.integers(1, 50, rows) * 10_000,
            "SEX": rng.integers(1, 3, rows),
            "EDUCATION": rng.integers(1, 5, rows),
            "MARRIAGE": rng.integers(1, 4, rows),
            "AGE": rng.integers(21, 70, rows),
        }
    )
    for column in PAY_STATUS_COLUMNS:
        frame[column] = rng.integers(-2, 9, rows)
    for column in BILL_COLUMNS:
        frame[column] = rng.integers(-1_000, 200_000, rows)
    for column in PAYMENT_COLUMNS:
        frame[column] = rng.integers(0, 20_000, rows)
    frame[TARGET] = (rng.random(rows) < 0.22).astype(int)
    return frame[CLEAN_COLUMNS]


def raw_like(frame: pd.DataFrame) -> pd.DataFrame:
    return frame.rename(columns={ID_COLUMN: "ID", "PAY_1": "PAY_0", TARGET: "default payment next month"})


# ---------------------------------------------------------------- data


def test_clean_frame_renames_and_folds_undocumented_codes():
    raw = raw_like(synthetic_clean_frame(20))
    raw.loc[0, "EDUCATION"] = 6
    raw.loc[1, "EDUCATION"] = 0
    raw.loc[2, "MARRIAGE"] = 0
    cleaned = clean_credit_frame(raw)
    assert list(cleaned.columns) == CLEAN_COLUMNS
    assert set(cleaned["EDUCATION"]) <= {1, 2, 3, 4}
    assert set(cleaned["MARRIAGE"]) <= {1, 2, 3}
    assert cleaned.loc[0, "EDUCATION"] == 4 and cleaned.loc[2, "MARRIAGE"] == 3


@pytest.mark.parametrize(
    "corrupt",
    [
        lambda f: f.drop(columns=["AGE"]),
        lambda f: f.assign(ID=1),
        lambda f: f.assign(**{"default payment next month": 2}),
        lambda f: f.assign(LIMIT_BAL=0),
    ],
)
def test_clean_frame_rejects_bad_data(corrupt):
    with pytest.raises(DatasetError):
        clean_credit_frame(corrupt(raw_like(synthetic_clean_frame(20))))


def test_checksum_mismatch_raises(tmp_path):
    path = tmp_path / "fake.zip"
    path.write_bytes(b"not the dataset")
    with pytest.raises(DatasetError, match="Checksum mismatch"):
        verify_checksum(path)


# ---------------------------------------------------------------- features


def hand_made_row() -> pd.DataFrame:
    row = {ID_COLUMN: 1, "LIMIT_BAL": 100_000, "SEX": 1, "EDUCATION": 2, "MARRIAGE": 1, "AGE": 30, TARGET: 0}
    row.update(dict(zip(PAY_STATUS_COLUMNS, [2, 0, -1, -1, 1, 0])))
    # BILL_AMT1 (newest) .. BILL_AMT6 (oldest): rises by 10,000 each month.
    row.update(dict(zip(BILL_COLUMNS, [60_000, 50_000, 40_000, 30_000, 20_000, 10_000])))
    row.update(dict(zip(PAYMENT_COLUMNS, [5_000] * 6)))
    return pd.DataFrame([row])


def test_engineered_feature_formulas():
    out = add_engineered_features(hand_made_row()).iloc[0]
    assert out["utilization_latest"] == pytest.approx(0.6)
    assert out["utilization_mean"] == pytest.approx(0.35)
    assert out["utilization_max"] == pytest.approx(0.6)
    assert out["payment_ratio"] == pytest.approx(30_000 / 210_000)
    assert out["bill_trend"] == pytest.approx(0.1)  # +10,000 a month on a 100,000 limit
    assert out["late_payment_count"] == 2
    assert out["max_delay_months"] == 2
    assert out["months_paid_in_full"] == 2
    assert out["avg_spend_ratio"] == pytest.approx(0.15)  # 10,000 + 5,000 each month
    assert out["zero_balance_flag"] == 0


def test_payment_ratio_when_nothing_billed_and_cap():
    row = hand_made_row()
    row[BILL_COLUMNS] = 0
    assert add_engineered_features(row).iloc[0]["payment_ratio"] == 1.0
    row[BILL_COLUMNS] = 1_000
    assert add_engineered_features(row).iloc[0]["payment_ratio"] == 2.0


def test_protected_and_id_columns_never_reach_the_model():
    X, y = split_features_target(synthetic_clean_frame(50))
    assert list(X.columns) == MODEL_FEATURES
    for column in [*EXCLUDED_COLUMNS, ID_COLUMN, TARGET]:
        assert column not in X.columns
    assert X.index.equals(y.index)


# ---------------------------------------------------------------- split


@pytest.fixture
def xy():
    return split_features_target(synthetic_clean_frame(1_000))


def test_holdout_split_is_disjoint_stratified_and_deterministic(xy):
    X, y = xy
    first, second = make_holdout_split(X, y), make_holdout_split(X, y)
    assert first.test_ids == second.test_ids
    assert set(first.X_train.index).isdisjoint(first.X_test.index)
    assert len(first.X_train) + len(first.X_test) == len(X)
    assert len(first.X_test) == 200
    assert abs(first.y_train.mean() - first.y_test.mean()) < 0.01


def test_saved_split_round_trip_and_tamper_check(xy, tmp_path):
    X, y = xy
    split = make_holdout_split(X, y)
    path = tmp_path / "split.json"
    save_split(split, path)
    restored = apply_saved_split(X, y, path)
    assert sorted(restored.test_ids) == sorted(split.test_ids)

    tampered = path.read_text().replace(f"[{split.test_ids[0]},", f"[{split.X_train.index[0]},", 1)
    path.write_text(tampered)
    with pytest.raises(ValueError, match="corrupted"):
        apply_saved_split(X, y, path)


def test_cv_folds_stay_inside_training_data(xy):
    X, y = xy
    split = make_holdout_split(X, y)
    test_ids = set(split.test_ids)
    folds = list(cv_splitter().split(split.X_train, split.y_train))
    assert len(folds) == 15
    for train_idx, valid_idx in folds:
        assert set(train_idx).isdisjoint(valid_idx)
        used = set(split.X_train.index[train_idx]) | set(split.X_train.index[valid_idx])
        assert used.isdisjoint(test_ids)


# ---------------------------------------------------------------- preprocessing


def test_iqr_clipper_learns_bounds_and_skips_flat_columns():
    train = np.array([[0.0, 0.0], [1.0, 0.0], [2.0, 0.0], [3.0, 0.0], [4.0, 1.0]])
    clipper = IQRClipper(k=1.0).fit(train)
    assert clipper.lower_[0] == pytest.approx(-1.0) and clipper.upper_[0] == pytest.approx(5.0)
    assert np.isinf(clipper.lower_[1]) and np.isinf(clipper.upper_[1])
    clipped = clipper.transform(np.array([[100.0, 7.0], [-100.0, -7.0]]))
    assert clipped.tolist() == [[5.0, 7.0], [-1.0, -7.0]]


def test_preprocessor_statistics_come_from_training_rows_only(xy):
    X, y = xy
    split = make_holdout_split(X, y)
    poisoned_test = split.X_test.copy()
    poisoned_test[["LIMIT_BAL", "BILL_AMT1"]] *= 1_000  # extreme values that would shift any leaked statistic

    clean = build_preprocessor().fit(split.X_train)
    also_trained_on_train = build_preprocessor().fit(split.X_train)
    # Same training rows → identical learned state, whatever the test rows look like.
    assert np.allclose(
        clean.named_transformers_["continuous"]["scale"].mean_,
        also_trained_on_train.named_transformers_["continuous"]["scale"].mean_,
    )
    leaky = build_preprocessor().fit(pd.concat([split.X_train, poisoned_test]))
    assert not np.allclose(
        clean.named_transformers_["continuous"]["scale"].mean_,
        leaky.named_transformers_["continuous"]["scale"].mean_,
    )
    # Training rows come out standardised using only their own statistics.
    train_out = as_frame(clean, split.X_train)
    assert train_out["AGE"].mean() == pytest.approx(0.0, abs=1e-9)
    assert train_out["AGE"].std(ddof=0) == pytest.approx(1.0)
    # Test values are clipped to bounds learned on train, so extremes cannot blow up.
    test_out = as_frame(clean, poisoned_test)
    continuous = clean.named_transformers_["continuous"]
    position = list(continuous.feature_names_in_).index("LIMIT_BAL")
    upper = continuous["clip"].upper_[position]
    scaled_upper = (upper - continuous["scale"].mean_[position]) / continuous["scale"].scale_[position]
    assert test_out["LIMIT_BAL"].max() == pytest.approx(scaled_upper)


def test_unknown_category_at_test_time_is_ignored(xy):
    X, y = xy
    preprocessor = build_preprocessor().fit(X)
    odd = X.head(3).copy()
    odd["EDUCATION"] = 9
    out = as_frame(preprocessor, odd)
    education = [column for column in out.columns if column.startswith("EDUCATION_")]
    assert (out[education] == 0).all().all()


def test_tree_preprocessor_skips_scaling(xy):
    X, _ = xy
    out = as_frame(build_preprocessor(scale=False, clip_k=None).fit(X), X)
    assert out["LIMIT_BAL"].equals(X["LIMIT_BAL"].astype(float))


def test_full_pipeline_runs_inside_cross_validation(xy):
    X, y = xy
    split = make_holdout_split(X, y)
    pipeline = make_model_pipeline(LogisticRegression(max_iter=500, class_weight="balanced"))
    scores = cross_val_score(pipeline, split.X_train, split.y_train, cv=cv_splitter(n_repeats=1), scoring="roc_auc")
    assert len(scores) == 5 and np.all((scores >= 0) & (scores <= 1))


# ---------------------------------------------------------------- ledger


def test_monthly_category_shares_sum_to_one_per_month():
    from utils.calculations import monthly_category_shares

    ledger = pd.DataFrame(
        {
            "date": pd.to_datetime(["2026-01-02", "2026-01-05", "2026-01-09", "2026-02-01", "2026-02-03"]),
            "type": ["expense", "expense", "income", "expense", "expense"],
            "category": ["Food", "Rent ", "Salary", "food", "Fun"],
            "amount": [25.0, 75.0, 1000.0, 10.0, 30.0],
        }
    )
    shares = monthly_category_shares(ledger)
    assert list(shares.columns) == ["food", "fun", "rent"]
    assert np.allclose(shares.sum(axis=1), 1.0)
    assert shares.loc["2026-01-01", "rent"] == pytest.approx(0.75)
    assert monthly_category_shares(ledger[ledger["type"] == "income"]).empty
