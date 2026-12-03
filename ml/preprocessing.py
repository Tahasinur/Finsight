"""Leakage-safe preprocessing.

Every step that learns something from data (medians, clipping bounds, scaling,
category lists) is a scikit-learn transformer inside one ``Pipeline``. When the
pipeline is fitted inside cross-validation, each step only ever sees that
fold's training rows, so validation and test rows cannot influence it.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

from ml.features import CATEGORICAL_FEATURES, CONTINUOUS_FEATURES, DISCRETE_FEATURES, MONEY_FEATURES


class IQRClipper(BaseEstimator, TransformerMixin):
    """Clip each column to [Q1 − k·IQR, Q3 + k·IQR], with bounds learned in ``fit``.

    Outliers are capped rather than removed, so no rows (and no labels) are dropped.
    """

    def __init__(self, k: float = 3.0):
        self.k = k

    def fit(self, X, y=None):
        values = np.asarray(X, dtype=float)
        q1 = np.nanpercentile(values, 25, axis=0)
        q3 = np.nanpercentile(values, 75, axis=0)
        iqr = q3 - q1
        # A column with no spread in its middle half has no meaningful IQR bounds: leave it unclipped.
        self.lower_ = np.where(iqr > 0, q1 - self.k * iqr, -np.inf)
        self.upper_ = np.where(iqr > 0, q3 + self.k * iqr, np.inf)
        self.n_features_in_ = values.shape[1]
        return self

    def transform(self, X):
        values = np.asarray(X, dtype=float)
        return np.clip(values, self.lower_, self.upper_)

    def get_feature_names_out(self, input_features=None):
        return np.asarray(input_features if input_features is not None else [], dtype=object)


def signed_log1p(values):
    """log(1 + |x|) keeping the sign; tames heavy-tailed money amounts (bills can be negative)."""
    values = np.asarray(values, dtype=float)
    return np.sign(values) * np.log1p(np.abs(values))


def build_preprocessor(
    scale: bool = True,
    clip_k: float | None = 3.0,
    continuous_features: list[str] | None = None,
    discrete_features: list[str] | None = None,
    money_features: list[str] | None = None,
    categorical_features: list[str] | None = None,
) -> ColumnTransformer:
    """Unfitted preprocessing for the credit-default features.

    ``scale=False`` suits tree models, which do not need scaling or log transforms.
    """
    continuous_features = CONTINUOUS_FEATURES if continuous_features is None else continuous_features
    discrete_features = DISCRETE_FEATURES if discrete_features is None else discrete_features
    money_features = MONEY_FEATURES if money_features is None else money_features
    categorical_features = CATEGORICAL_FEATURES if categorical_features is None else categorical_features

    def numeric_steps(log_transform: bool, clip: bool) -> list:
        steps: list = [("impute", SimpleImputer(strategy="median"))]
        if scale and log_transform:
            steps.append(("log", FunctionTransformer(signed_log1p, feature_names_out="one-to-one")))
        if clip and clip_k is not None:
            steps.append(("clip", IQRClipper(k=clip_k)))
        if scale:
            steps.append(("scale", StandardScaler()))
        return steps

    transformers = [
        ("continuous", Pipeline(numeric_steps(log_transform=False, clip=True)), continuous_features),
        ("discrete", Pipeline(numeric_steps(log_transform=False, clip=False)), discrete_features),
        ("money", Pipeline(numeric_steps(log_transform=True, clip=True)), money_features),
        (
            "categorical",
            Pipeline(
                [
                    ("impute", SimpleImputer(strategy="most_frequent")),
                    ("encode", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
                ]
            ),
            categorical_features,
        ),
    ]
    return ColumnTransformer(
        [(name, pipeline, columns) for name, pipeline, columns in transformers if columns],
        verbose_feature_names_out=False,
    )


def make_model_pipeline(estimator, scale: bool = True, clip_k: float | None = 3.0) -> Pipeline:
    """Preprocessing and a model in one object, so CV refits both on each fold."""
    return Pipeline([("preprocess", build_preprocessor(scale=scale, clip_k=clip_k)), ("model", estimator)])


def transformed_feature_names(fitted_preprocessor: ColumnTransformer) -> list[str]:
    return [str(name) for name in fitted_preprocessor.get_feature_names_out()]


def as_frame(fitted_preprocessor: ColumnTransformer, X: pd.DataFrame) -> pd.DataFrame:
    """Transform and return a labelled DataFrame (for EDA and explanations)."""
    return pd.DataFrame(
        fitted_preprocessor.transform(X),
        columns=transformed_feature_names(fitted_preprocessor),
        index=X.index,
    )
