"""Build and run notebooks/model_report.ipynb from the files `python -m ml.train` wrote to artifacts/.

    python scripts/build_report_notebook.py

The notebook only reads artifacts; it does not train anything.
"""

from __future__ import annotations

from pathlib import Path

import nbformat as nbf
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "notebooks" / "model_report.ipynb"


def md(text: str):
    return nbf.v4.new_markdown_cell(text.strip())


def code(text: str):
    return nbf.v4.new_code_cell(text.strip())


CELLS = [
    md(
        """
# FinSight AI: model report

Every number below is read from `artifacts/`, which `python -m ml.train` writes. Nothing is trained here,
so the notebook runs top to bottom in a few seconds. Run the training script first if a file is missing.
Educational work, not financial advice.
"""
    ),
    code(
        """
import json
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from IPython.display import Image, display

root = Path.cwd()
while not (root / "artifacts").exists() and root != root.parent:
    root = root.parent
art = root / "artifacts"
load = lambda *p: json.loads((art.joinpath(*p)).read_text())
pd.set_option("display.precision", 3)
pd.set_option("display.width", 140)
risk, seg = load("risk", "metrics.json"), load("clustering", "uci_behaviour_metrics.json")
cat, ano = load("categorizer", "metrics.json"), load("anomaly", "metrics.json")
print("quick smoke runs:", {k: v.get("quick") for k, v in {"risk": risk, "categorizer": cat, "anomaly": ano}.items()})
"""
    ),
    md(
        """
## 1. Risk Score

Data: UCI *Default of Credit Card Clients* (30,000 holders, Taiwan, 2005). Sex and marital status are never used.
Money amounts are expressed as a share of the credit limit, so any currency works.
The test split (20%) is locked and scored once, at the end. Models are compared by repeated stratified
cross-validation on the training rows only.
"""
    ),
    code(
        """
print(f"{risk['rows']:,} people, {risk['default_rate']:.1%} defaulted; {risk['train_rows']:,} train / {risk['test_rows']:,} test; {risk['cv_folds']} CV folds")
cv = pd.DataFrame(risk["cv"]).sort_values("roc_auc_mean", ascending=False)
cv[["model", "family", "roc_auc_mean", "roc_auc_std", "pr_auc_mean", "brier_mean"]]
"""
    ),
    code(
        """
fig, ax = plt.subplots(figsize=(7, 4.5))
top = cv.iloc[::-1]
ax.barh(top["model"], top["roc_auc_mean"], xerr=top["roc_auc_std"], color="#0d5c4e")
ax.set_xlim(0.45, 0.82); ax.set_xlabel("Cross-validated ROC-AUC (mean ± std)"); ax.set_title("Model comparison, training data only")
plt.tight_layout(); plt.show()
"""
    ),
    code(
        """
st = risk["statistics"]
print(f"Friedman chi-square {st['statistic']:.1f}, p = {st['p_value']:.2g}; Nemenyi critical difference {st['critical_difference']:.2f} mean ranks over {st['folds']} folds")
print(st["note"])
pd.DataFrame(st["ranks"])
"""
    ),
    code(
        """
print(f"Chosen: {risk['chosen_model']} (isotonic calibration), warning line {risk['threshold']:.2f} "
      f"(a missed default costs {risk['costs']['missed_default']:g}x a false alarm)")
pd.DataFrame([risk["final_test"]]).T.rename(columns={0: "locked test split"})
"""
    ),
    code(
        """
pd.DataFrame(risk["test"])[["model", "roc_auc", "pr_auc", "brier", "accuracy", "balanced_accuracy", "precision", "recall", "f1"]]
"""
    ),
    code(
        """
fig, axes = plt.subplots(1, 3, figsize=(13, 3.8))
for ax, key, title, labels in zip(axes, ["roc", "pr", "calibration"], ["ROC", "Precision-recall", "Calibration"],
                                  [("False positive rate", "True positive rate"), ("Recall", "Precision"), ("Predicted", "Observed")]):
    pts = risk["curves"][key]
    ax.plot([p["x"] for p in pts], [p["y"] for p in pts], color="#0d5c4e", marker="o" if key == "calibration" else None)
    if key != "pr": ax.plot([0, 1], [0, 1], "--", color="grey", lw=1)
    ax.set(title=title, xlabel=labels[0], ylabel=labels[1])
plt.tight_layout(); plt.show()
"""
    ),
    md("### Tuning, ablation and explanations"),
    code(
        """
display(pd.DataFrame(risk["tuning"])[["model", "method", "trials", "cv_roc_auc"]])
display(pd.DataFrame(risk["ablation"]))
"""
    ),
    code(
        """
shap = pd.DataFrame(risk["shap"]["Final (calibrated)"]).iloc[::-1]
fig, ax = plt.subplots(figsize=(7, 5))
ax.barh(shap["feature"], shap["importance"], color="#0d5c4e"); ax.set_xlabel("Mean |SHAP value| (probability points)")
ax.set_title("What drives the final model"); plt.tight_layout(); plt.show()
"""
    ),
    md(
        """
## 2. Spending segments

Four clustering algorithms scored by three validity indices; the final segment model is chosen by silhouette.
Outcomes (default rate) describe each segment but were never used to build it.
"""
    ),
    code(
        """
print("chosen k:", seg["chosen_k"], "| final algorithm:", seg["final_algorithm"], "| people:", f"{seg['rows']:,}")
display(pd.DataFrame(seg["profiles"])[["name", "size", "share", "utilization_mean", "payment_ratio", "late_payment_count", "outcome_rate"]])
display(Image(filename=str(art / "clustering" / "figures" / "uci_behaviour_pca.png")))
"""
    ),
    md(
        """
## 3. Smart categorization

A TF-IDF text classifier. Synthetic descriptions are split by merchant so no merchant is on both sides. A real UK ledger
(MoneyData) is split by merchant too: half is used to learn from and to choose how much to lean on it, and the other half
is scored once, with merchants the model never saw.
"""
    ),
    code(
        """
print("chosen:", cat["chosen_model"])
print("synthetic, unseen merchants:", {k: round(v, 3) for k, v in cat["synthetic_test"].items() if k != "rows"})
if cat["real_test"]:
    print(f"real ledger, unseen merchants ({cat['real_test']['rows']:,} rows): accuracy {cat['real_test']['accuracy']:.3f} "
          f"(before learning from real rows: {cat['real_baseline']['accuracy']:.3f})")
    display(pd.DataFrame(cat["real_by_label"]))
    display(pd.DataFrame(cat["real_by_confidence"]))
else:
    print("real-ledger test not run (MoneyData file missing)")
"""
    ),
    md(
        """
## 4. Unusual spend

An Isolation Forest fitted on one person's own history. Tested on simulated card holders with another person's
purchases mixed in. Compared with a rule that looks only at how large the amount is.
"""
    ),
    code(
        """
print(f"{ano['evaluation_users']:,} evaluation users, {ano['evaluation_payments']:,} payments, {ano['injected_rate']:.2%} injected; settings {ano['params']}")
display(pd.DataFrame(ano["tuning"]))
pd.DataFrame(ano["evaluation"])
"""
    ),
    md(
        """
## Limits

- The datasets only approximate a personal ledger; the real ones are old or narrow.
- Anomaly results are on injected anomalies in synthetic data.
- Risk Score is a calibrated estimate from 2005 Taiwan card data and says nothing certain about any one person.
- Educational guidance, not financial advice.
"""
    ),
]


def main() -> None:
    notebook = nbf.v4.new_notebook(cells=CELLS)
    notebook.metadata["kernelspec"] = {"display_name": "Python 3", "language": "python", "name": "python3"}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    NotebookClient(notebook, timeout=300, kernel_name="python3", resources={"metadata": {"path": str(ROOT)}}).execute()
    nbf.write(notebook, OUT)
    print(f"wrote {OUT.relative_to(ROOT)} ({len(notebook.cells)} cells, executed)")


if __name__ == "__main__":
    main()
