"""Offline machine-learning pipeline for FinSight AI.

Everything in this package runs outside the web app: it loads the public
dataset, engineers features, splits the data, fits models and writes the
results to ``artifacts/``. The app only reads those saved results.
"""
