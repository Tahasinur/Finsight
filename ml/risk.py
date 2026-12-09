"""Risk Score: chance of missing next month's card repayment (UCI Default of Credit Card Clients).

Every money amount is expressed as a share of the credit limit. The data is in New Taiwan
dollars, so this is what lets a person type their history in any currency.

Order of work, all of it on the training split until the very last step:
baselines, ensembles and an MLP in repeated stratified CV; tuning (grid, random, Optuna);
Friedman + Nemenyi on the CV scores; the cluster-feature ablation; isotonic calibration and a
cost-based threshold. Then the locked test split is scored once.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from scipy.stats import friedmanchisquare, loguniform, randint, rankdata, studentized_range
from sklearn.base import BaseEstimator, ClassifierMixin, TransformerMixin
from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.cluster import KMeans
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier, StackingClassifier, VotingClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import (
    GridSearchCV,
    RandomizedSearchCV,
    RepeatedStratifiedKFold,
    StratifiedKFold,
    cross_val_predict,
    cross_validate,
)
from sklearn.naive_bayes import GaussianNB
from sklearn.neighbors import KNeighborsClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier

from ml.data import BILL_COLUMNS, ID_COLUMN, PAY_STATUS_COLUMNS, PAYMENT_COLUMNS, TARGET
from ml.features import add_engineered_features
from ml.preprocessing import build_preprocessor
from ml.splits import RANDOM_SEED, load_or_create_split, make_holdout_split

BILL_RATIOS = [f"bill_ratio_{m}" for m in range(1, 7)]
PAY_RATIOS = [f"pay_ratio_{m}" for m in range(1, 7)]
DISCRETE = [*PAY_STATUS_COLUMNS, "late_payment_count", "max_delay_months", "months_paid_in_full", "zero_balance_flag"]
CONTINUOUS = [
    "AGE",
    "utilization_latest",
    "utilization_mean",
    "utilization_max",
    "payment_ratio",
    "bill_trend",
    "avg_spend_ratio",
    *BILL_RATIOS,
    *PAY_RATIOS,
]
CATEGORICAL = ["EDUCATION"]
RISK_FEATURES = [*CONTINUOUS, *DISCRETE, *CATEGORICAL]

# Inputs a person can recognise; each group is explained as one reason.
FEATURE_GROUPS = {
    "Repayment record": [*PAY_STATUS_COLUMNS, "late_payment_count", "max_delay_months", "months_paid_in_full"],
    "How much of the limit is used": ["utilization_latest", "utilization_mean", "utilization_max", "zero_balance_flag", *BILL_RATIOS],
    "How much gets paid back": ["payment_ratio", *PAY_RATIOS],
    "Spending and balance trend": ["bill_trend", "avg_spend_ratio"],
    "Age and education": ["AGE", "EDUCATION"],
}

# A missed default costs more than a false alarm. Used only to place the decision threshold.
COST_MISSED_DEFAULT = 5.0
COST_FALSE_ALARM = 1.0


def risk_frame(raw: pd.DataFrame) -> pd.DataFrame:
    """Row-wise features from UCI-shaped rows (also used for one person's input in the app)."""
    out = add_engineered_features(raw)
    limit = out["LIMIT_BAL"].astype(float)
    for month, (bill, paid) in enumerate(zip(BILL_COLUMNS, PAYMENT_COLUMNS), start=1):
        out[f"bill_ratio_{month}"] = out[bill].astype(float) / limit
        out[f"pay_ratio_{month}"] = out[paid].astype(float) / limit
    features = out[RISK_FEATURES].astype(float).copy()
    features["EDUCATION"] = features["EDUCATION"].astype(int)
    return features


def preprocessor(extra: list[str] | None = None):
    return build_preprocessor(
        scale=True,
        continuous_features=[*CONTINUOUS, *(extra or [])],
        discrete_features=DISCRETE,
        money_features=[],
        categorical_features=CATEGORICAL,
    )


def pipeline(estimator) -> Pipeline:
    return Pipeline([("preprocess", preprocessor()), ("model", estimator)])


class SubsampledSVC(SVC):
    """RBF SVM fitted on a fixed random subset: the full kernel matrix is too slow for repeated CV."""

    max_rows = 4000

    def fit(self, X, y, sample_weight=None):
        if len(y) > self.max_rows:
            rows = np.random.default_rng(RANDOM_SEED).choice(len(y), self.max_rows, replace=False)
            X, y = np.asarray(X)[rows], np.asarray(y)[rows]
        return super().fit(X, y)


def candidates(seed: int = RANDOM_SEED, quick: bool = False) -> dict[str, tuple[str, object]]:
    trees = 60 if quick else 300
    forest = RandomForestClassifier(n_estimators=trees, min_samples_leaf=20, max_features="sqrt", random_state=seed)
    boosting = HistGradientBoostingClassifier(learning_rate=0.05, max_iter=60 if quick else 250, max_leaf_nodes=15, l2_regularization=1.0, random_state=seed)
    logistic = LogisticRegression(max_iter=3000, C=0.5)
    members = [("logistic", logistic), ("forest", forest), ("boosting", boosting)]
    return {
        "Dummy (class rate)": ("Baseline", pipeline(DummyClassifier(strategy="prior"))),
        "Logistic regression": ("Baseline", pipeline(logistic)),
        "KNN": ("Baseline", pipeline(KNeighborsClassifier(n_neighbors=75))),
        "Decision tree": ("Baseline", pipeline(DecisionTreeClassifier(max_depth=5, min_samples_leaf=50, random_state=seed))),
        "Naive Bayes": ("Baseline", pipeline(GaussianNB())),
        "SVM (RBF)": ("Baseline", pipeline(CalibratedClassifierCV(SubsampledSVC(C=1.0), method="sigmoid", cv=3))),
        "Random forest": ("Ensemble", pipeline(forest)),
        "Gradient boosting": ("Ensemble", pipeline(boosting)),
        "Soft voting": ("Ensemble", pipeline(VotingClassifier(members, voting="soft"))),
        "Stacking": ("Ensemble", pipeline(StackingClassifier(members, final_estimator=LogisticRegression(max_iter=2000), cv=3))),
        "MLP (early stopping)": (
            "Neural net",
            pipeline(MLPClassifier(hidden_layer_sizes=(32, 16), alpha=1e-3, early_stopping=True, n_iter_no_change=10, max_iter=200, random_state=seed)),
        ),
    }


def tune(X: pd.DataFrame, y: pd.Series, seed: int = RANDOM_SEED, quick: bool = False, log=print) -> tuple[dict, list[dict]]:
    """Three search strategies, each on 3-fold CV of the training rows."""
    folds = StratifiedKFold(n_splits=3, shuffle=True, random_state=seed)
    tuned, report = {}, []

    log("  grid search: logistic regression")
    grid = GridSearchCV(pipeline(LogisticRegression(max_iter=3000)), {"model__C": [0.01, 0.1, 0.5, 2.0, 10.0]}, scoring="roc_auc", cv=folds, n_jobs=-1)
    grid.fit(X, y)
    tuned["Logistic regression (grid)"] = ("Tuned", grid.best_estimator_)
    report.append({"model": "Logistic regression", "method": "Grid", "trials": 5, "cv_roc_auc": float(grid.best_score_), "params": grid.best_params_})

    log("  random search: random forest")
    n_iter = 2 if quick else 12
    search = RandomizedSearchCV(
        pipeline(RandomForestClassifier(n_estimators=60 if quick else 200, random_state=seed)),
        {"model__min_samples_leaf": randint(5, 60), "model__max_depth": [6, 8, 10, 14, None], "model__max_features": ["sqrt", 0.3, 0.5]},
        n_iter=n_iter,
        scoring="roc_auc",
        cv=folds,
        n_jobs=-1,
        random_state=seed,
    )
    search.fit(X, y)
    tuned["Random forest (random search)"] = ("Tuned", search.best_estimator_)
    report.append({"model": "Random forest", "method": "Random", "trials": n_iter, "cv_roc_auc": float(search.best_score_), "params": search.best_params_})

    log("  Optuna: gradient boosting")
    import optuna

    optuna.logging.set_verbosity(optuna.logging.WARNING)

    def build(params: dict) -> Pipeline:
        return pipeline(HistGradientBoostingClassifier(random_state=seed, **params))

    def objective(trial) -> float:
        params = {
            "learning_rate": trial.suggest_float("learning_rate", 0.01, 0.15, log=True),
            "max_iter": trial.suggest_int("max_iter", 40, 80) if quick else trial.suggest_int("max_iter", 100, 450),
            "max_leaf_nodes": trial.suggest_int("max_leaf_nodes", 7, 63),
            "min_samples_leaf": trial.suggest_int("min_samples_leaf", 20, 200),
            "l2_regularization": trial.suggest_float("l2_regularization", 1e-3, 10.0, log=True),
        }
        scores = cross_validate(build(params), X, y, cv=folds, scoring="roc_auc", n_jobs=-1)
        return float(scores["test_score"].mean())

    trials = 3 if quick else 30
    study = optuna.create_study(direction="maximize", sampler=optuna.samplers.TPESampler(seed=seed))
    study.optimize(objective, n_trials=trials)
    tuned["Gradient boosting (Optuna)"] = ("Tuned", build(study.best_params).fit(X, y))
    report.append({"model": "Gradient boosting", "method": "Optuna (TPE)", "trials": trials, "cv_roc_auc": float(study.best_value), "params": study.best_params})
    return tuned, report


SCORING = {"roc_auc": "roc_auc", "pr_auc": "average_precision", "brier": "neg_brier_score"}


def cross_validate_all(models: dict, X: pd.DataFrame, y: pd.Series, folds, log=print) -> tuple[list[dict], dict[str, np.ndarray]]:
    rows, fold_scores = [], {}
    for name, (family, estimator) in models.items():
        started = time.perf_counter()
        scores = cross_validate(estimator, X, y, cv=folds, scoring=SCORING, n_jobs=-1)
        auc = scores["test_roc_auc"]
        fold_scores[name] = auc
        rows.append(
            {
                "model": name,
                "family": family,
                "roc_auc_mean": float(auc.mean()),
                "roc_auc_std": float(auc.std()),
                "pr_auc_mean": float(scores["test_pr_auc"].mean()),
                "pr_auc_std": float(scores["test_pr_auc"].std()),
                "brier_mean": float(-scores["test_brier"].mean()),
                "seconds": round(time.perf_counter() - started, 1),
            }
        )
        log(f"  CV {name}: ROC-AUC {auc.mean():.4f} ± {auc.std():.4f} ({rows[-1]['seconds']}s)")
    return rows, fold_scores


def friedman_nemenyi(fold_scores: dict[str, np.ndarray], alpha: float = 0.05) -> dict:
    """Friedman test on per-fold ROC-AUC, with the Nemenyi critical difference of mean ranks."""
    names = list(fold_scores)
    table = np.column_stack([fold_scores[name] for name in names])
    n, k = table.shape
    statistic, p_value = friedmanchisquare(*table.T)
    ranks = np.vstack([rankdata(-row) for row in table]).mean(axis=0)
    q = studentized_range.ppf(1 - alpha, k, 10_000) / np.sqrt(2)
    critical = float(q * np.sqrt(k * (k + 1) / (6 * n)))
    ordered = sorted(zip(names, ranks), key=lambda item: item[1])
    best_name, best_rank = ordered[0]
    return {
        "statistic": float(statistic),
        "p_value": float(p_value),
        "critical_difference": critical,
        "folds": int(n),
        "ranks": [{"model": name, "mean_rank": float(rank), "differs_from_best": bool(rank - best_rank > critical)} for name, rank in ordered],
        "best": best_name,
        "note": "CV folds share training rows, so read these p-values as indicative.",
    }


class AnchorDistances(BaseEstimator, TransformerMixin):
    """Append the distance to a few anchor points: K-Means centres, or random rows as the control."""

    def __init__(self, mode: str = "kmeans", n_anchors: int = 4, seed: int = RANDOM_SEED):
        self.mode = mode
        self.n_anchors = n_anchors
        self.seed = seed

    def fit(self, X, y=None):
        values = np.asarray(X, dtype=float)
        if self.mode == "kmeans":
            self.anchors_ = KMeans(n_clusters=self.n_anchors, n_init=10, random_state=self.seed).fit(values).cluster_centers_
        else:
            rows = np.random.default_rng(self.seed).choice(len(values), self.n_anchors, replace=False)
            self.anchors_ = values[rows]
        return self

    def transform(self, X):
        values = np.asarray(X, dtype=float)
        distances = np.sqrt(((values[:, None, :] - self.anchors_[None, :, :]) ** 2).sum(axis=2))
        return np.hstack([values, distances])


def ablation(X: pd.DataFrame, y: pd.Series, folds, seed: int = RANDOM_SEED) -> list[dict]:
    """Do cluster-distance features help more than distances to random points?"""
    results = []
    for label, extra in [("No extra features", None), ("Cluster distances", "kmeans"), ("Random-anchor control", "random")]:
        for model_name, model in [
            ("Logistic regression", LogisticRegression(max_iter=3000)),
            ("Gradient boosting", HistGradientBoostingClassifier(learning_rate=0.05, max_iter=150, max_leaf_nodes=15, random_state=seed)),
        ]:
            steps = [("preprocess", preprocessor())]
            if extra:
                steps.append(("anchors", AnchorDistances(mode=extra, seed=seed)))
            steps.append(("model", model))
            scores = cross_validate(Pipeline(steps), X, y, cv=folds, scoring="roc_auc", n_jobs=-1)["test_score"]
            results.append({"features": label, "model": model_name, "roc_auc_mean": float(scores.mean()), "roc_auc_std": float(scores.std())})
    return results


def best_threshold(y: np.ndarray, probability: np.ndarray) -> tuple[float, list[dict]]:
    """Threshold with the lowest expected cost per person."""
    curve = []
    for threshold in np.round(np.arange(0.05, 0.96, 0.01), 2):
        predicted = probability >= threshold
        missed = float(np.sum((y == 1) & ~predicted))
        false_alarm = float(np.sum((y == 0) & predicted))
        curve.append({"threshold": float(threshold), "cost": (COST_MISSED_DEFAULT * missed + COST_FALSE_ALARM * false_alarm) / len(y)})
    return min(curve, key=lambda point: point["cost"])["threshold"], curve


def test_metrics(y: np.ndarray, probability: np.ndarray, threshold: float) -> dict:
    predicted = (probability >= threshold).astype(int)
    return {
        "roc_auc": float(roc_auc_score(y, probability)),
        "pr_auc": float(average_precision_score(y, probability)),
        "brier": float(brier_score_loss(y, probability)),
        "accuracy": float(accuracy_score(y, predicted)),
        "balanced_accuracy": float(balanced_accuracy_score(y, predicted)),
        "precision": float(precision_score(y, predicted, zero_division=0)),
        "recall": float(recall_score(y, predicted, zero_division=0)),
        "f1": float(f1_score(y, predicted, zero_division=0)),
    }


def _thin(x, y, points: int = 80) -> list[dict]:
    index = np.unique(np.linspace(0, len(x) - 1, min(points, len(x))).astype(int))
    return [{"x": float(x[i]), "y": float(y[i])} for i in index]


def curves(y: np.ndarray, probability: np.ndarray) -> dict:
    fpr, tpr, _ = roc_curve(y, probability)
    precision, recall, _ = precision_recall_curve(y, probability)
    observed, predicted = calibration_curve(y, probability, n_bins=10, strategy="quantile")
    return {
        "roc": _thin(fpr, tpr),
        "pr": _thin(recall[::-1], precision[::-1]),
        "calibration": [{"x": float(p), "y": float(o)} for p, o in zip(predicted, observed)],
    }


def explain(models: dict, final, X_train: pd.DataFrame, X_test: pd.DataFrame, y_test: pd.Series, seed: int, quick: bool, log=print) -> dict:
    """Permutation importance and SHAP values for every model, in terms of the model's own inputs.

    SHAP uses the same model-agnostic (permutation) explainer for every model, with the training
    rows as the reference, so the numbers can be compared across models.
    """
    import shap

    size = min(len(X_test), 300 if quick else 1500)
    rows = np.random.default_rng(seed).choice(len(X_test), size, replace=False)
    Xs, ys = X_test.iloc[rows], y_test.iloc[rows]
    shap_rows = 40 if quick else 100
    reference = X_train.sample(min(len(X_train), 50), random_state=seed)
    columns = list(X_test.columns)
    permutation, shap_values = {}, {}
    everything = {**{name: estimator for name, (_, estimator) in models.items() if not name.startswith("Dummy")}, "Final (calibrated)": final}
    for name, estimator in everything.items():
        result = permutation_importance(estimator, Xs, ys, scoring="roc_auc", n_repeats=2 if quick else 3, random_state=seed, n_jobs=-1)
        order = np.argsort(result.importances_mean)[::-1][:12]
        permutation[name] = [{"feature": columns[i], "importance": float(result.importances_mean[i])} for i in order]

        def predict(values, estimator=estimator):
            frame = pd.DataFrame(values, columns=columns)
            frame["EDUCATION"] = frame["EDUCATION"].round().astype(int)
            return estimator.predict_proba(frame)[:, 1]

        explainer = shap.Explainer(predict, shap.maskers.Independent(reference.to_numpy(dtype=float), max_samples=len(reference)), algorithm="permutation")
        values = np.asarray(explainer(Xs.iloc[:shap_rows].to_numpy(dtype=float), max_evals=2 * len(columns) + 1).values)
        strength = np.abs(values).mean(axis=0)
        order = np.argsort(strength)[::-1][:15]
        shap_values[name] = [{"feature": columns[i], "importance": float(strength[i])} for i in order]
        log(f"  explained: {name}")
    return {"permutation": permutation, "shap": shap_values, "shap_rows": int(shap_rows)}


def save_figures(metrics: dict, out_dir: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    folder = out_dir / "figures"
    folder.mkdir(parents=True, exist_ok=True)
    for key, title, xlabel, ylabel in [
        ("roc", "ROC curve (test)", "False positive rate", "True positive rate"),
        ("pr", "Precision-recall curve (test)", "Recall", "Precision"),
        ("calibration", "Calibration (test)", "Predicted", "Observed"),
    ]:
        points = metrics["curves"][key]
        figure, axis = plt.subplots(figsize=(5, 4))
        axis.plot([p["x"] for p in points], [p["y"] for p in points], marker="o" if key == "calibration" else None)
        if key != "pr":
            axis.plot([0, 1], [0, 1], "--", color="grey", linewidth=1)
        axis.set(title=title, xlabel=xlabel, ylabel=ylabel)
        figure.tight_layout()
        figure.savefig(folder / f"{key}.png", dpi=130)
        plt.close(figure)


def train_risk(raw: pd.DataFrame, out_dir: Path, split_path: Path | None = None, quick: bool = False, seed: int = RANDOM_SEED, log=print) -> dict:
    """Run the whole supervised pipeline and write ``model.joblib`` + ``metrics.json``."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    X = risk_frame(raw)
    X.index = raw[ID_COLUMN].to_numpy()
    y = raw[TARGET].astype(int).set_axis(X.index)
    split = load_or_create_split(X, y, split_path) if split_path else make_holdout_split(X, y)
    X_train, y_train, X_test, y_test = split.X_train, split.y_train, split.X_test, split.y_test
    folds = RepeatedStratifiedKFold(n_splits=3 if quick else 5, n_repeats=1 if quick else 3, random_state=seed)

    log("Tuning (training rows only)")
    tuned, tuning_report = tune(X_train, y_train, seed, quick, log)
    models = {**candidates(seed, quick), **tuned}
    log("Cross-validation")
    cv_rows, fold_scores = cross_validate_all(models, X_train, y_train, folds, log)
    stats = friedman_nemenyi(fold_scores)
    log("Ablation")
    ablation_rows = ablation(X_train, y_train, folds, seed)

    chosen = max((row for row in cv_rows if row["family"] != "Baseline" or row["model"] == "Logistic regression"), key=lambda r: r["roc_auc_mean"])["model"]
    log(f"Calibrating {chosen}")
    inner = StratifiedKFold(n_splits=3 if quick else 5, shuffle=True, random_state=seed)
    final = CalibratedClassifierCV(models[chosen][1], method="isotonic", cv=inner)
    out_of_fold = cross_val_predict(final, X_train, y_train, cv=inner, method="predict_proba", n_jobs=-1)[:, 1]
    threshold, cost_curve = best_threshold(y_train.to_numpy(), out_of_fold)
    final.fit(X_train, y_train)

    log("Scoring the locked test split")
    test_rows, fitted = [], {}
    for name, (family, estimator) in models.items():
        fitted[name] = (family, estimator.fit(X_train, y_train))
        probability = fitted[name][1].predict_proba(X_test)[:, 1]
        test_rows.append({"model": name, "family": family, "threshold": 0.5, **test_metrics(y_test.to_numpy(), probability, 0.5)})
    probability = final.predict_proba(X_test)[:, 1]
    final_scores = test_metrics(y_test.to_numpy(), probability, threshold)

    log("Explaining")
    explanations = explain(fitted, final, X_train, X_test, y_test, seed, quick, log)

    # Typical (median) values of the training people, for per-person explanations in the app.
    typical = X_train.median(numeric_only=True).to_dict()
    typical["EDUCATION"] = int(X_train["EDUCATION"].mode().iloc[0])

    metrics = {
        "quick": quick,
        "rows": int(len(X)),
        "train_rows": int(len(X_train)),
        "test_rows": int(len(X_test)),
        "default_rate": float(y.mean()),
        "features": RISK_FEATURES,
        "cv_folds": int(folds.get_n_splits()),
        "cv": cv_rows,
        "tuning": tuning_report,
        "statistics": stats,
        "ablation": ablation_rows,
        "chosen_model": chosen,
        "threshold": float(threshold),
        "costs": {"missed_default": COST_MISSED_DEFAULT, "false_alarm": COST_FALSE_ALARM},
        "cost_curve": cost_curve,
        "test": test_rows,
        "final_test": final_scores,
        "confusion_matrix": confusion_matrix(y_test, probability >= threshold).tolist(),
        "curves": curves(y_test.to_numpy(), probability),
        **explanations,
    }
    (out_dir / "metrics.json").write_text(json.dumps(metrics, indent=2, default=float))
    joblib.dump(
        {
            "model": final,
            "chosen_model": chosen,
            "threshold": float(threshold),
            "typical": typical,
            "default_rate": float(y_train.mean()),
            "test": final_scores,
        },
        out_dir / "model.joblib",
        compress=3,
    )
    save_figures(metrics, out_dir)
    return metrics
