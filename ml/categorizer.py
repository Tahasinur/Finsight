"""Smart Categorization: a text classifier from transaction description to category.

Trained on synthetic US bank descriptions, split by merchant so no merchant is on both sides,
then checked once on a real UK ledger it never saw (MoneyData).
"""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression, SGDClassifier
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_recall_fscore_support
from sklearn.model_selection import GroupKFold, GroupShuffleSplit, cross_validate
from sklearn.naive_bayes import ComplementNB
from sklearn.pipeline import FeatureUnion, Pipeline

from ml.splits import RANDOM_SEED
from ml.text_data import grouped_split, labelled_only, merchant_key


def model_text(description: str, transaction_type: str) -> str:
    """The same "[debit] …" / "[credit] …" form the training data uses."""
    prefix = "[credit]" if str(transaction_type).strip().lower() == "income" else "[debit]"
    return f"{prefix} {str(description).strip()}"


def _vectoriser() -> FeatureUnion:
    return FeatureUnion(
        [
            ("words", TfidfVectorizer(lowercase=True, ngram_range=(1, 2), min_df=2, sublinear_tf=True)),
            ("chars", TfidfVectorizer(lowercase=True, analyzer="char_wb", ngram_range=(3, 5), min_df=3, sublinear_tf=True)),
        ]
    )


def candidates(seed: int = RANDOM_SEED) -> dict[str, Pipeline]:
    return {
        "Logistic regression": Pipeline([("text", _vectoriser()), ("model", LogisticRegression(C=5.0, max_iter=2000))]),
        "Linear SVM (SGD)": Pipeline([("text", _vectoriser()), ("model", SGDClassifier(loss="modified_huber", alpha=1e-5, random_state=seed))]),
        "Complement naive Bayes": Pipeline([("text", _vectoriser()), ("model", ComplementNB(alpha=0.3))]),
    }


def _scores(model: Pipeline, frame: pd.DataFrame) -> dict:
    predicted = model.predict(frame["text"])
    return {
        "rows": int(len(frame)),
        "accuracy": float(accuracy_score(frame["category"], predicted)),
        "macro_f1": float(f1_score(frame["category"], predicted, average="macro", labels=sorted(frame["category"].unique()), zero_division=0)),
    }


def real_report(model: Pipeline, real: pd.DataFrame, labels: list[str]) -> dict:
    """Scores on held-out real rows: their merchants were not used for training or for any choice."""
    real_labelled = real
    predicted = model.predict(real_labelled["text"])
    precision, recall, f1, support = precision_recall_fscore_support(real_labelled["category"], predicted, labels=labels, zero_division=0)
    confidence = model.predict_proba(real_labelled["text"]).max(axis=1)
    by_confidence = []
    for threshold in [0.0, 0.5, 0.7, 0.9]:
        mask = confidence >= threshold
        if mask.any():
            by_confidence.append({"min_confidence": threshold, "share": float(mask.mean()), "accuracy": float(accuracy_score(real_labelled["category"].to_numpy()[mask], predicted[mask]))})
    return {
        "real_test": _scores(model, real_labelled),
        "real_by_label": [{"category": c, "precision": float(p), "recall": float(r), "f1": float(f), "rows": int(s)} for c, p, r, f, s in zip(labels, precision, recall, f1, support) if s],
        "real_confusion": confusion_matrix(real_labelled["category"], predicted, labels=labels).tolist(),
        "real_by_confidence": by_confidence,
    }


REAL_WEIGHTS = [0, 1, 3]  # how many times the real training rows are repeated next to the synthetic ones


def _fit(name: str, synthetic: pd.DataFrame, real_train: pd.DataFrame | None, weight: int, seed: int) -> Pipeline:
    frames = [synthetic] + ([real_train] * weight if real_train is not None and weight else [])
    data = pd.concat(frames, ignore_index=True)
    return candidates(seed)[name].fit(data["text"], data["category"])


def train_categorizer(synthetic: pd.DataFrame, real: pd.DataFrame | None, out_dir: Path, quick: bool = False, seed: int = RANDOM_SEED, log=print) -> dict:
    """Train on synthetic descriptions, optionally plus half of a real ledger.

    The real ledger is split by merchant into a development half and a test half. The
    development half is used to learn from and to choose how much to lean on it (cross-validated
    by merchant); the test half is scored once, with merchants the model has never seen.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    if quick and len(synthetic) > 6000:
        synthetic = synthetic.sample(6000, random_state=seed).reset_index(drop=True)
    train, test = grouped_split(synthetic, seed=seed)
    groups = train["text"].map(merchant_key)
    folds = GroupKFold(n_splits=3 if quick else 5)

    cv_rows = []
    for name, model in candidates(seed).items():
        scores = cross_validate(model, train["text"], train["category"], groups=groups, cv=folds, scoring=["accuracy", "f1_macro"], n_jobs=-1)
        cv_rows.append(
            {
                "model": name,
                "accuracy_mean": float(scores["test_accuracy"].mean()),
                "accuracy_std": float(scores["test_accuracy"].std()),
                "macro_f1_mean": float(scores["test_f1_macro"].mean()),
            }
        )
        log(f"  CV {name}: macro F1 {cv_rows[-1]['macro_f1_mean']:.4f}")
    chosen = max(cv_rows, key=lambda r: r["macro_f1_mean"])["model"]

    real_metrics: dict = {"real_test": None, "real_baseline": None, "real_by_label": [], "real_confusion": [], "real_by_confidence": [], "real_weight_cv": [], "real_weight": 0, "real_train_rows": 0}
    real_train = None
    weight = 0
    if real is not None:
        labelled = labelled_only(real)
        splitter = GroupShuffleSplit(n_splits=1, test_size=0.5, random_state=seed)
        dev_index, test_index = next(splitter.split(labelled, labelled["category"], labelled["text"].map(merchant_key)))
        real_train, real_test = labelled.iloc[dev_index].reset_index(drop=True), labelled.iloc[test_index].reset_index(drop=True)
        dev_groups = real_train["text"].map(merchant_key)
        weight_rows = []
        for candidate in REAL_WEIGHTS:
            accuracies = []
            for fit_index, check_index in GroupKFold(n_splits=3 if quick else 4).split(real_train, real_train["category"], dev_groups):
                model = _fit(chosen, train, real_train.iloc[fit_index], candidate, seed)
                check = real_train.iloc[check_index]
                accuracies.append(accuracy_score(check["category"], model.predict(check["text"])))
            weight_rows.append({"weight": candidate, "accuracy": float(np.mean(accuracies))})
            log(f"  real rows x{candidate}: development accuracy {weight_rows[-1]['accuracy']:.3f}")
        weight = max(weight_rows, key=lambda r: r["accuracy"])["weight"]
        baseline = _fit(chosen, train, None, 0, seed)
        model = _fit(chosen, train, real_train, weight, seed)
        labels = [str(c) for c in model.classes_]
        real_metrics = {
            **real_report(model, real_test, labels),
            "real_baseline": _scores(baseline, real_test),
            "real_weight_cv": weight_rows,
            "real_weight": int(weight),
            "real_train_rows": int(len(real_train)),
        }
    else:
        model = _fit(chosen, train, None, 0, seed)
        labels = [str(c) for c in model.classes_]

    metrics = {
        "quick": quick,
        "chosen_model": chosen,
        "labels": labels,
        "train_rows": int(len(train)),
        "cv": cv_rows,
        "synthetic_test": _scores(model, test),
        **real_metrics,
    }
    (out_dir / "metrics.json").write_text(json.dumps(metrics, indent=2))
    joblib.dump({"model": model, "chosen_model": chosen, "labels": labels}, out_dir / "model.joblib", compress=3)
    return metrics


def predict_categories(bundle: dict, descriptions: list[str], types: list[str]) -> list[tuple[str, float]]:
    if not descriptions:
        return []
    texts = [model_text(d, t) for d, t in zip(descriptions, types)]
    probabilities = bundle["model"].predict_proba(texts)
    best = np.argmax(probabilities, axis=1)
    labels = bundle["model"].classes_
    return [(str(labels[i]), float(probabilities[row, i])) for row, i in enumerate(best)]
