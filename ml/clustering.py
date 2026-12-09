"""Customer segmentation: four clustering algorithms, internal validity indices and segment profiles.

What this module does, in order:

1. Builds a scaled behaviour matrix. The preprocessor (impute → IQR clip → scale,
   with a signed log for money columns) is fitted on the **training split only**,
   so the saved segment model can later be used as a feature without leaking test rows.
2. Sweeps K-Means, Agglomerative (Ward), Gaussian Mixture and DBSCAN, scoring each
   with Silhouette (higher is better), Calinski-Harabasz (higher) and Davies-Bouldin (lower).
3. Picks the number of segments per algorithm by mean rank across the three indices,
   inside ``SELECT_K_RANGE``. Two segments are scored but not selectable: a two-way split
   is too coarse to give a person useful advice.
4. Checks stability (bootstrap refits compared with the Adjusted Rand Index), profiles each
   segment in original units and gives it a plain-language name.
5. Saves a ``SegmentModel`` (preprocessor + K-Means or GMM + names) that the app loads to
   assign a person to a Spending Profile.

Agglomerative Ward needs the full pairwise distance matrix (24,000 rows ≈ 2.3 GB), and
DBSCAN's neighbourhood lists grow quickly, so both run on a fixed random sample of the
training rows. K-Means and GMM use every training row; Silhouette is estimated on a sample.

Datasets: UCI credit-card behaviour (``ml/features.py``) and, once the files are present,
Berka account profiles (``ml/berka_data.py``). The two are clustered separately.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN, AgglomerativeClustering, KMeans
from sklearn.compose import ColumnTransformer
from sklearn.decomposition import PCA
from sklearn.metrics import (
    adjusted_rand_score,
    calinski_harabasz_score,
    davies_bouldin_score,
    silhouette_score,
)
from sklearn.mixture import GaussianMixture
from sklearn.neighbors import NearestNeighbors

from ml.data import PROJECT_ROOT
from ml.preprocessing import build_preprocessor
from ml.splits import RANDOM_SEED


ARTIFACTS_DIR = PROJECT_ROOT / "artifacts" / "clustering"
K_RANGE = range(2, 9)
SELECT_K_RANGE = range(3, 9)
SAMPLE_SIZE = 6_000  # rows used for Agglomerative, DBSCAN and Silhouette estimates
BOOTSTRAP_ROUNDS = 10
NOISE_LABEL = -1


# ---------------------------------------------------------------------------
# Feature sets
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class FeatureSet:
    """Which columns to cluster on, how to preprocess them and how to name segments.

    ``traits`` maps a column to (name when high, name when low). A segment is named after
    the trait where its centre sits furthest from the overall mean (in standard units).
    """

    name: str
    continuous: list[str]
    discrete: list[str] = field(default_factory=list)
    money: list[str] = field(default_factory=list)
    traits: dict[str, tuple[str | None, str | None]] = field(default_factory=dict)
    fallback_name: str = "Typical"

    @property
    def columns(self) -> list[str]:
        return [*self.continuous, *self.discrete, *self.money]

    def preprocessor(self) -> ColumnTransformer:
        return build_preprocessor(
            scale=True,
            continuous_features=self.continuous,
            discrete_features=self.discrete,
            money_features=self.money,
            categorical_features=[],
        )


UCI_BEHAVIOUR = FeatureSet(
    name="uci_behaviour",
    continuous=["utilization_mean", "payment_ratio", "bill_trend", "avg_spend_ratio"],
    discrete=["late_payment_count", "months_paid_in_full"],
    traits={
        "late_payment_count": ("Behind on payments", "Never late"),
        "months_paid_in_full": ("Pays in full", None),
        "utilization_mean": ("Carries a high balance", "Low balance"),
        "avg_spend_ratio": ("Heavy spender", "Light spender"),
        "payment_ratio": ("Pays down fast", "Pays the minimum"),
        "bill_trend": ("Balance growing", "Balance shrinking"),
    },
    fallback_name="Steady middle",
)

BERKA_PROFILE = FeatureSet(
    name="berka_profile",
    continuous=[
        "outflow_to_inflow",
        "transactions_per_month",
        "share_household",
        "share_insurance",
        "share_loan_payment",
        "share_card",
        "share_cash",
        "share_transfer",
        "share_fees",
        "balance_cv",
        "negative_month_share",
    ],
    discrete=["penalty_interest_count", "has_pension_income"],
    money=["mean_monthly_inflow", "mean_monthly_outflow", "balance_mean", "balance_min"],
    traits={
        "share_cash": ("Cash-first", None),
        "share_household": ("Bills and household", None),
        "share_transfer": ("Sends transfers", None),
        "share_card": ("Card spender", None),
        "share_loan_payment": ("Repaying a loan", None),
        "has_pension_income": ("Pensioner", None),
        "penalty_interest_count": ("Overdraft-prone", None),
        "outflow_to_inflow": ("Spends what comes in", "Saver"),
        "balance_mean": ("Large cushion", "Thin cushion"),
        "transactions_per_month": ("Very active", "Quiet account"),
    },
    fallback_name="Everyday banker",
)


# ---------------------------------------------------------------------------
# Scoring helpers
# ---------------------------------------------------------------------------


def sample_index(n_rows: int, size: int = SAMPLE_SIZE, seed: int = RANDOM_SEED) -> np.ndarray:
    """Fixed random row positions (all rows when the data is small)."""
    if n_rows <= size:
        return np.arange(n_rows)
    return np.sort(np.random.default_rng(seed).choice(n_rows, size=size, replace=False))


def internal_scores(Z: np.ndarray, labels: np.ndarray, seed: int = RANDOM_SEED) -> dict:
    """Silhouette / Calinski-Harabasz / Davies-Bouldin on non-noise points.

    Returns NaNs when fewer than two clusters remain, so a degenerate run can never win.
    """
    labels = np.asarray(labels)
    kept = labels != NOISE_LABEL
    n_clusters = len(np.unique(labels[kept]))
    result = {
        "n_clusters": int(n_clusters),
        "noise_share": float(1 - kept.mean()),
        "silhouette": float("nan"),
        "calinski_harabasz": float("nan"),
        "davies_bouldin": float("nan"),
    }
    if n_clusters < 2 or n_clusters >= kept.sum():
        return result
    Zk, lk = Z[kept], labels[kept]
    sample = min(len(Zk), SAMPLE_SIZE)
    result["silhouette"] = float(silhouette_score(Zk, lk, sample_size=sample, random_state=seed))
    result["calinski_harabasz"] = float(calinski_harabasz_score(Zk, lk))
    result["davies_bouldin"] = float(davies_bouldin_score(Zk, lk))
    return result


def rank_k(scores: pd.DataFrame, allowed=SELECT_K_RANGE) -> int:
    """Best k by mean rank of the three indices; ties go to the smaller k."""
    table = scores.loc[scores["k"].isin(list(allowed))].dropna(subset=["silhouette"])
    if table.empty:
        raise ValueError("No valid clustering in the allowed k range.")
    mean_rank = (
        table["silhouette"].rank(ascending=False)
        + table["calinski_harabasz"].rank(ascending=False)
        + table["davies_bouldin"].rank(ascending=True)
    ) / 3
    ordered = table.assign(mean_rank=mean_rank).sort_values(["mean_rank", "k"])
    return int(ordered.iloc[0]["k"])


def knee_eps(Z: np.ndarray, min_samples: int) -> float:
    """DBSCAN radius from the knee of the sorted k-nearest-neighbour distance curve.

    The knee is the point furthest from the straight line joining the curve's ends.
    """
    distances, _ = NearestNeighbors(n_neighbors=min_samples).fit(Z).kneighbors(Z)
    curve = np.sort(distances[:, -1])
    x = np.linspace(0.0, 1.0, len(curve))
    span = curve[-1] - curve[0]
    if span <= 0:
        return float(curve[-1]) or 1e-6
    y = (curve - curve[0]) / span
    knee = int(np.argmax(x - y))  # convex, increasing curve: largest gap below the diagonal
    return float(max(curve[knee], 1e-6))


# ---------------------------------------------------------------------------
# Algorithm sweeps
# ---------------------------------------------------------------------------


def _kmeans(k: int, seed: int) -> KMeans:
    return KMeans(n_clusters=k, n_init=10, random_state=seed)


def _gmm(k: int, seed: int) -> GaussianMixture:
    return GaussianMixture(n_components=k, covariance_type="full", n_init=3, reg_covar=1e-4, random_state=seed)


def sweep(Z: np.ndarray, k_range=K_RANGE, seed: int = RANDOM_SEED) -> pd.DataFrame:
    """Score K-Means and GMM (all rows) and Agglomerative Ward (sample) for every k."""
    rows = []
    sample = sample_index(len(Z), seed=seed)
    Zs = Z[sample]
    for k in k_range:
        km = _kmeans(k, seed).fit(Z)
        rows.append({"algorithm": "kmeans", "k": k, "inertia": float(km.inertia_), **internal_scores(Z, km.labels_, seed)})

        gmm = _gmm(k, seed).fit(Z)
        rows.append({"algorithm": "gmm", "k": k, "bic": float(gmm.bic(Z)), **internal_scores(Z, gmm.predict(Z), seed)})

        agg = AgglomerativeClustering(n_clusters=k, linkage="ward").fit(Zs)
        rows.append({"algorithm": "agglomerative", "k": k, **internal_scores(Zs, agg.labels_, seed)})
    return pd.DataFrame(rows)


def run_dbscan(Z: np.ndarray, seed: int = RANDOM_SEED) -> dict:
    """DBSCAN on the sample with ``min_samples = 2 × dimensions`` and a knee-picked radius."""
    sample = sample_index(len(Z), seed=seed)
    Zs = Z[sample]
    min_samples = 2 * Z.shape[1]
    eps = knee_eps(Zs, min_samples)
    labels = DBSCAN(eps=eps, min_samples=min_samples).fit_predict(Zs)
    sizes = pd.Series(labels[labels != NOISE_LABEL]).value_counts()
    return {
        "algorithm": "dbscan",
        "eps": eps,
        "min_samples": min_samples,
        "largest_cluster_share": float(sizes.max() / len(labels)) if len(sizes) else 0.0,
        **internal_scores(Zs, labels, seed),
    }


def bootstrap_stability(Z: np.ndarray, k: int, algorithm: str, rounds: int = BOOTSTRAP_ROUNDS, seed: int = RANDOM_SEED) -> dict:
    """Refit on bootstrap resamples and compare labels on all rows with the reference fit (ARI)."""
    make = _kmeans if algorithm == "kmeans" else _gmm
    reference = make(k, seed).fit(Z).predict(Z)
    rng = np.random.default_rng(seed)
    aris = []
    for round_ in range(rounds):
        rows = rng.choice(len(Z), size=len(Z), replace=True)
        labels = make(k, seed + round_ + 1).fit(Z[rows]).predict(Z)
        aris.append(adjusted_rand_score(reference, labels))
    return {"ari_mean": float(np.mean(aris)), "ari_std": float(np.std(aris)), "rounds": rounds}


# ---------------------------------------------------------------------------
# Profiles and names
# ---------------------------------------------------------------------------


def segment_profiles(X: pd.DataFrame, labels: np.ndarray, columns: list[str], outcome: pd.Series | None = None) -> pd.DataFrame:
    """Size, share and median of each feature per segment, in original units.

    ``outcome`` (e.g. next-month default) is only described here, never used to fit:
    a big difference in outcome between segments is external evidence they mean something.
    """
    frame = X[columns].copy()
    frame["segment"] = np.asarray(labels)
    grouped = frame.groupby("segment")
    profile = grouped[columns].median()
    profile.insert(0, "size", grouped.size())
    profile.insert(1, "share", profile["size"] / len(frame))
    if outcome is not None:
        profile["outcome_rate"] = pd.Series(np.asarray(outcome), index=frame.index).groupby(frame["segment"]).mean()
    return profile


def name_segments(centres: pd.DataFrame, feature_set: FeatureSet, min_z: float = 0.25) -> dict[int, str]:
    """Plain-language name per segment from standardised centres (rows = segments).

    Every (segment, trait direction) pair is scored by |z|; the strongest pairs are handed
    out first, each name used once. Segments with no trait above ``min_z`` get the fallback.
    """
    candidates = []
    for column, (high, low) in feature_set.traits.items():
        if column not in centres.columns:
            continue
        for segment, z in centres[column].items():
            label = high if z > 0 else low
            if label and abs(z) >= min_z:
                candidates.append((abs(z), int(segment), label))
    names: dict[int, str] = {}
    used: set[str] = set()
    for _, segment, label in sorted(candidates, key=lambda item: (-item[0], item[1], item[2])):
        if segment not in names and label not in used:
            names[segment] = label
            used.add(label)
    fallback_count = 0
    for segment in centres.index:
        if int(segment) not in names:
            fallback_count += 1
            suffix = "" if fallback_count == 1 else f" {fallback_count}"
            names[int(segment)] = f"{feature_set.fallback_name}{suffix}"
    return dict(sorted(names.items()))


# ---------------------------------------------------------------------------
# The saved model
# ---------------------------------------------------------------------------


@dataclass
class SegmentModel:
    """Fitted preprocessor + clusterer + names; ``assign`` maps feature rows to segments."""

    feature_set: FeatureSet
    preprocessor: ColumnTransformer
    clusterer: KMeans | GaussianMixture
    names: dict[int, str]

    def transform(self, X: pd.DataFrame) -> np.ndarray:
        return self.preprocessor.transform(X[self.feature_set.columns])

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        return self.clusterer.predict(self.transform(X))

    def assign(self, X: pd.DataFrame) -> pd.DataFrame:
        labels = self.predict(X)
        return pd.DataFrame(
            {"segment": labels, "segment_name": [self.names[int(label)] for label in labels]},
            index=X.index,
        )

    def save(self, path: Path) -> Path:
        import joblib

        if type(self).__module__ == "__main__":
            # A pickle of "__main__.SegmentModel" cannot be loaded by the app.
            raise RuntimeError("SegmentModel must be imported from ml.clustering before saving, not run as __main__")
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self, path)
        return path

    @staticmethod
    def load(path: Path) -> "SegmentModel":
        import joblib

        return joblib.load(path)


@dataclass
class ClusteringReport:
    feature_set: str
    rows: int
    scores: pd.DataFrame
    dbscan: dict
    chosen_k: dict[str, int]
    stability: dict[str, dict]
    final_algorithm: str
    profiles: pd.DataFrame
    model: SegmentModel
    embedding: np.ndarray  # scaled matrix, kept for plots

    def to_dict(self) -> dict:
        def clean(value):
            if isinstance(value, float) and not np.isfinite(value):
                return None
            return value

        return {
            "feature_set": self.feature_set,
            "rows": self.rows,
            "chosen_k": self.chosen_k,
            "final_algorithm": self.final_algorithm,
            "segment_names": {str(key): value for key, value in self.model.names.items()},
            "stability": self.stability,
            "dbscan": {key: clean(value) for key, value in self.dbscan.items()},
            "scores": [{key: clean(value) for key, value in row.items()} for row in self.scores.to_dict("records")],
            "profiles": json.loads(self.profiles.reset_index().to_json(orient="records")),
        }


def fit_segments(
    X: pd.DataFrame,
    feature_set: FeatureSet,
    outcome: pd.Series | None = None,
    k_range=K_RANGE,
    select_k_range=SELECT_K_RANGE,
    bootstrap_rounds: int = BOOTSTRAP_ROUNDS,
    seed: int = RANDOM_SEED,
) -> ClusteringReport:
    """Run the full comparison on training rows and return metrics, profiles and the final model.

    The final model is K-Means or GMM (the two that can place a new person), whichever has the
    higher silhouette at its chosen k; K-Means wins ties because its segments are easier to explain.
    """
    preprocessor = feature_set.preprocessor().fit(X[feature_set.columns])
    Z = preprocessor.transform(X[feature_set.columns])

    scores = sweep(Z, k_range=k_range, seed=seed)
    chosen = {algo: rank_k(scores[scores["algorithm"] == algo], select_k_range) for algo in ["kmeans", "gmm", "agglomerative"]}
    dbscan = run_dbscan(Z, seed=seed)

    stability = {algo: bootstrap_stability(Z, chosen[algo], algo, bootstrap_rounds, seed) for algo in ["kmeans", "gmm"]}

    def silhouette_at(algo):
        row = scores[(scores["algorithm"] == algo) & (scores["k"] == chosen[algo])]
        return float(row["silhouette"].iloc[0])

    final = "kmeans" if silhouette_at("kmeans") >= silhouette_at("gmm") else "gmm"
    clusterer = (_kmeans if final == "kmeans" else _gmm)(chosen[final], seed).fit(Z)
    labels = clusterer.predict(Z)

    centres = pd.DataFrame(Z, columns=feature_set.columns).groupby(labels).mean()
    names = name_segments(centres, feature_set)
    profiles = segment_profiles(X, labels, feature_set.columns, outcome)
    profiles.insert(0, "name", [names[int(segment)] for segment in profiles.index])

    model = SegmentModel(feature_set, preprocessor, clusterer, names)
    return ClusteringReport(
        feature_set=feature_set.name,
        rows=len(X),
        scores=scores,
        dbscan=dbscan,
        chosen_k=chosen,
        stability=stability,
        final_algorithm=final,
        profiles=profiles,
        model=model,
        embedding=Z,
    )


# ---------------------------------------------------------------------------
# Figures and artifacts
# ---------------------------------------------------------------------------


def save_figures(report: ClusteringReport, out_dir: Path, seed: int = RANDOM_SEED) -> list[Path]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    prefix = report.feature_set

    # 1. Index curves per algorithm.
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.6))
    for metric, ax, better in zip(
        ["silhouette", "calinski_harabasz", "davies_bouldin"], axes, ["higher", "higher", "lower"]
    ):
        for algo, group in report.scores.groupby("algorithm"):
            ax.plot(group["k"], group[metric], marker="o", label=algo)
        ax.set_title(f"{metric.replace('_', '-').title()} ({better} is better)")
        ax.set_xlabel("number of segments (k)")
    axes[0].legend()
    fig.tight_layout()
    paths.append(out_dir / f"{prefix}_indices.png")
    fig.savefig(paths[-1], dpi=130)
    plt.close(fig)

    # 2. PCA scatter of the final segments (sample of rows).
    sample = sample_index(len(report.embedding), size=4_000, seed=seed)
    Zs = report.embedding[sample]
    labels = report.model.clusterer.predict(Zs)
    pca = PCA(n_components=2, random_state=seed).fit(report.embedding)
    points = pca.transform(Zs)
    fig, ax = plt.subplots(figsize=(7, 5.5))
    for segment, name in report.model.names.items():
        mask = labels == segment
        ax.scatter(points[mask, 0], points[mask, 1], s=6, alpha=0.5, label=name)
    ratio = pca.explained_variance_ratio_
    ax.set_xlabel(f"PC1 ({ratio[0]:.0%} of variance)")
    ax.set_ylabel(f"PC2 ({ratio[1]:.0%} of variance)")
    ax.set_title(f"{report.final_algorithm} segments, k={len(report.model.names)}")
    ax.legend(markerscale=3, fontsize=8)
    fig.tight_layout()
    paths.append(out_dir / f"{prefix}_pca.png")
    fig.savefig(paths[-1], dpi=130)
    plt.close(fig)

    # 3. Heatmap of standardised segment centres.
    columns = report.model.feature_set.columns
    centres = pd.DataFrame(report.embedding, columns=columns).groupby(report.model.clusterer.predict(report.embedding)).mean()
    fig, ax = plt.subplots(figsize=(1.0 + 0.9 * len(columns), 0.6 + 0.55 * len(centres)))
    limit = float(np.nanmax(np.abs(centres.to_numpy()))) or 1.0
    image = ax.imshow(centres.to_numpy(), cmap="RdBu_r", vmin=-limit, vmax=limit, aspect="auto")
    ax.set_xticks(range(len(columns)), columns, rotation=40, ha="right", fontsize=8)
    ax.set_yticks(range(len(centres)), [report.model.names[int(s)] for s in centres.index], fontsize=8)
    for (row, col), value in np.ndenumerate(centres.to_numpy()):
        ax.text(col, row, f"{value:.1f}", ha="center", va="center", fontsize=7)
    fig.colorbar(image, ax=ax, label="standardised mean")
    ax.set_title("Segment centres (z-scores)")
    fig.tight_layout()
    paths.append(out_dir / f"{prefix}_centres.png")
    fig.savefig(paths[-1], dpi=130)
    plt.close(fig)
    return paths


def write_artifacts(report: ClusteringReport, out_dir: Path = ARTIFACTS_DIR) -> dict[str, Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    metrics_path = out_dir / f"{report.feature_set}_metrics.json"
    metrics_path.write_text(json.dumps(report.to_dict(), indent=2))
    model_path = report.model.save(out_dir / f"{report.feature_set}_segments.joblib")
    figures = save_figures(report, out_dir / "figures")
    return {"metrics": metrics_path, "model": model_path, **{path.stem: path for path in figures}}


# ---------------------------------------------------------------------------
# Dataset runners
# ---------------------------------------------------------------------------


def run_uci(out_dir: Path = ARTIFACTS_DIR) -> ClusteringReport:
    """Cluster UCI card holders on behaviour features (training split only)."""
    from ml.data import load_credit_default
    from ml.features import split_features_target
    from ml.splits import load_or_create_split

    X, y = split_features_target(load_credit_default())
    split = load_or_create_split(X, y)
    report = fit_segments(split.X_train, UCI_BEHAVIOUR, outcome=split.y_train)
    write_artifacts(report, out_dir)
    return report


def run_berka(out_dir: Path = ARTIFACTS_DIR) -> ClusteringReport:
    """Cluster Berka accounts on their full-history profiles.

    Loan outcomes are attached only as a description (accounts without a loan get NaN).
    """
    from ml.berka_data import BAD_LOAN_STATUSES, account_profiles, load_berka

    tables = load_berka()
    profiles = account_profiles(tables["trans"])
    profiles = profiles.loc[profiles["months_observed"] >= 6]
    loans = tables["loan"].set_index("account_id")["status"]
    outcome = loans.reindex(profiles.index).map(lambda s: float(s in BAD_LOAN_STATUSES) if isinstance(s, str) else np.nan)
    report = fit_segments(profiles, BERKA_PROFILE, outcome=outcome)
    write_artifacts(report, out_dir)
    return report


def summarise(report: ClusteringReport) -> str:
    lines = [f"== {report.feature_set}: {report.rows} rows =="]
    best = report.scores.merge(pd.DataFrame(report.chosen_k.items(), columns=["algorithm", "k"]))
    lines.append(best[["algorithm", "k", "silhouette", "calinski_harabasz", "davies_bouldin"]].round(3).to_string(index=False))
    db = report.dbscan
    lines.append(
        f"dbscan: eps={db['eps']:.3f}, clusters={db['n_clusters']}, noise={db['noise_share']:.1%}, "
        f"largest={db['largest_cluster_share']:.1%}, silhouette={db['silhouette']:.3f}"
    )
    for algo, stats in report.stability.items():
        lines.append(f"stability {algo}: ARI {stats['ari_mean']:.3f} ± {stats['ari_std']:.3f}")
    lines.append(f"final: {report.final_algorithm}")
    lines.append(report.profiles.round(3).to_string())
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("dataset", choices=["uci", "berka"], nargs="?", default="uci")
    args = parser.parse_args(argv)
    result = run_uci() if args.dataset == "uci" else run_berka()
    print(summarise(result))


if __name__ == "__main__":
    # Call through the importable module so the saved model pickles as
    # ml.clustering.SegmentModel; classes defined in __main__ cannot be loaded later.
    from ml import clustering

    clustering.main()
