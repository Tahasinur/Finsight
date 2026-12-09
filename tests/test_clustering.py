"""Phase B tests: clustering sweep, k selection, DBSCAN radius, naming and the saved segment model.

Synthetic frames with planted groups stand in for the real data, so no network is needed.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from ml.clustering import (
    NOISE_LABEL,
    UCI_BEHAVIOUR,
    BERKA_PROFILE,
    FeatureSet,
    SegmentModel,
    fit_segments,
    internal_scores,
    knee_eps,
    name_segments,
    rank_k,
    sample_index,
)


def planted_behaviour(rows_per_group: int = 150, seed: int = 0) -> tuple[pd.DataFrame, pd.Series, pd.Series]:
    """Three well-separated behaviour groups: late payers, full payers, high-balance revolvers."""
    rng = np.random.default_rng(seed)
    groups = [
        # utilization, payment_ratio, bill_trend, avg_spend, late_count, paid_in_full, default rate
        (0.80, 0.10, 0.02, 0.05, 5, 0, 0.6),
        (0.05, 1.50, 0.00, 0.20, 0, 6, 0.05),
        (0.90, 0.40, 0.05, 0.02, 0, 0, 0.2),
    ]
    frames, outcome = [], []
    for util, pay, trend, spend, late, full, rate in groups:
        frames.append(
            pd.DataFrame(
                {
                    "utilization_mean": rng.normal(util, 0.04, rows_per_group),
                    "payment_ratio": rng.normal(pay, 0.05, rows_per_group),
                    "bill_trend": rng.normal(trend, 0.005, rows_per_group),
                    "avg_spend_ratio": rng.normal(spend, 0.01, rows_per_group),
                    "late_payment_count": np.clip(rng.poisson(0.2, rows_per_group) + late, 0, 6),
                    "months_paid_in_full": np.clip(full - rng.poisson(0.2, rows_per_group), 0, 6),
                }
            )
        )
        outcome.append(rng.random(rows_per_group) < rate)
    X = pd.concat(frames, ignore_index=True)
    X.index = np.arange(1000, 1000 + len(X))
    truth = pd.Series(np.repeat([0, 1, 2], rows_per_group), index=X.index)
    y = pd.Series(np.concatenate(outcome).astype(int), index=X.index)
    return X, truth, y


@pytest.fixture(scope="module")
def report():
    X, _, y = planted_behaviour()
    return fit_segments(X, UCI_BEHAVIOUR, outcome=y, k_range=range(2, 6), select_k_range=range(3, 6), bootstrap_rounds=3)


def test_sample_index_is_fixed_and_bounded():
    assert np.array_equal(sample_index(50, size=100), np.arange(50))
    first, second = sample_index(10_000, size=500, seed=1), sample_index(10_000, size=500, seed=1)
    assert np.array_equal(first, second)
    assert len(np.unique(first)) == 500


def test_internal_scores_ignore_noise_and_reject_single_cluster():
    Z = np.vstack([np.zeros((20, 2)), np.ones((20, 2)) * 5, [[50.0, 50.0]]])
    labels = np.array([0] * 20 + [1] * 20 + [NOISE_LABEL])
    scores = internal_scores(Z + np.random.default_rng(0).normal(0, 0.1, Z.shape), labels)
    assert scores["n_clusters"] == 2
    assert scores["noise_share"] == pytest.approx(1 / 41)
    assert scores["silhouette"] > 0.9

    single = internal_scores(Z, np.zeros(len(Z), dtype=int))
    assert np.isnan(single["silhouette"])


def test_rank_k_uses_all_three_indices_and_respects_range():
    scores = pd.DataFrame(
        {
            "k": [2, 3, 4],
            "silhouette": [0.9, 0.6, 0.5],
            "calinski_harabasz": [10.0, 30.0, 20.0],
            "davies_bouldin": [0.2, 0.5, 0.9],
        }
    )
    assert rank_k(scores, allowed=range(2, 5)) == 2
    assert rank_k(scores, allowed=range(3, 5)) == 3
    with pytest.raises(ValueError):
        rank_k(scores, allowed=range(7, 9))


def test_knee_eps_lands_between_cluster_scale_and_gap():
    rng = np.random.default_rng(0)
    Z = np.vstack([rng.normal(0, 0.1, (200, 2)), rng.normal(10, 0.1, (200, 2)), rng.uniform(-20, 30, (10, 2))])
    eps = knee_eps(Z, min_samples=4)
    assert 0.01 < eps < 5


def test_planted_groups_are_recovered(report):
    from sklearn.metrics import adjusted_rand_score

    X, truth, _ = planted_behaviour()
    assert report.chosen_k["kmeans"] == 3
    assert report.final_algorithm in {"kmeans", "gmm"}
    assert adjusted_rand_score(truth, report.model.predict(X)) > 0.95
    assert report.stability["kmeans"]["ari_mean"] > 0.9


def test_report_covers_all_four_algorithms(report):
    assert set(report.scores["algorithm"]) == {"kmeans", "gmm", "agglomerative"}
    assert set(report.scores["k"]) == {2, 3, 4, 5}
    assert report.dbscan["algorithm"] == "dbscan"
    assert report.dbscan["min_samples"] == 2 * len(UCI_BEHAVIOUR.columns)
    payload = report.to_dict()
    assert payload["final_algorithm"] == report.final_algorithm
    assert len(payload["profiles"]) == len(report.model.names)


def test_profiles_describe_outcome_without_using_it(report):
    profiles = report.profiles
    assert profiles["size"].sum() == report.rows
    assert profiles["share"].sum() == pytest.approx(1.0)
    # The late-payer group has the highest planted default rate.
    late = profiles["late_payment_count"].idxmax()
    assert profiles.loc[late, "outcome_rate"] == profiles["outcome_rate"].max()

    X, _, y = planted_behaviour()
    shuffled = fit_segments(
        X, UCI_BEHAVIOUR, outcome=y.sample(frac=1, random_state=1).set_axis(y.index),
        k_range=range(3, 4), select_k_range=range(3, 4), bootstrap_rounds=1,
    )
    assert np.array_equal(shuffled.model.predict(X), report.model.predict(X))


def test_segment_names_are_unique_and_meaningful(report):
    names = report.model.names
    assert len(set(names.values())) == len(names)
    late = report.profiles["late_payment_count"].idxmax()
    assert names[int(late)] == "Behind on payments"


def test_name_segments_falls_back_when_nothing_stands_out():
    centres = pd.DataFrame({"late_payment_count": [0.1, -0.1], "utilization_mean": [0.0, 0.05]})
    names = name_segments(centres, UCI_BEHAVIOUR)
    assert names == {0: "Steady middle", 1: "Steady middle 2"}


def test_segment_model_round_trip(tmp_path, report):
    X, _, _ = planted_behaviour(rows_per_group=5, seed=3)
    path = report.model.save(tmp_path / "segments.joblib")
    loaded = SegmentModel.load(path)
    assigned = loaded.assign(X)
    assert list(assigned.index) == list(X.index)
    assert set(assigned["segment_name"]) <= set(report.model.names.values())
    assert np.array_equal(assigned["segment"].to_numpy(), report.model.predict(X))


def test_save_refuses_class_defined_in_main(tmp_path, report):
    # `python -m ml.clustering` runs the file as __main__; a model pickled from there
    # would reference __main__.SegmentModel and fail to load in the app.
    main_class = type("SegmentModel", (SegmentModel,), {"__module__": "__main__"})
    model = main_class(**vars(report.model))
    with pytest.raises(RuntimeError, match="__main__"):
        model.save(tmp_path / "segments.joblib")


def test_preprocessor_is_fitted_on_given_rows_only(report):
    # Scaling is learnt from the training rows: transformed training data is centred.
    X, _, _ = planted_behaviour()
    Z = report.model.transform(X)
    assert np.allclose(Z.mean(axis=0), 0.0, atol=1e-6)


def test_feature_sets_have_no_protected_attributes():
    for feature_set in (UCI_BEHAVIOUR, BERKA_PROFILE):
        assert not {"SEX", "MARRIAGE"} & set(feature_set.columns)
        assert set(feature_set.traits) <= set(feature_set.columns)
        assert len(feature_set.columns) == len(set(feature_set.columns))


def test_berka_feature_set_matches_profile_columns():
    from ml.berka_data import PROFILE_FEATURES

    assert set(BERKA_PROFILE.columns) <= set(PROFILE_FEATURES)


def test_custom_feature_set_with_money_columns():
    rng = np.random.default_rng(0)
    X = pd.DataFrame(
        {
            "ratio": np.concatenate([rng.normal(0, 0.1, 60), rng.normal(3, 0.1, 60), rng.normal(6, 0.1, 60)]),
            "amount": np.concatenate([rng.lognormal(3, 0.1, 60), rng.lognormal(6, 0.1, 60), rng.lognormal(9, 0.1, 60)]),
        }
    )
    feature_set = FeatureSet(name="toy", continuous=["ratio"], money=["amount"], traits={"amount": ("Big", "Small")})
    result = fit_segments(X, feature_set, k_range=range(2, 5), select_k_range=range(3, 5), bootstrap_rounds=2)
    assert result.chosen_k["kmeans"] == 3
    assert "Big" in result.model.names.values() and "Small" in result.model.names.values()
