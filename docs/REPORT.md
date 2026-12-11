# FinSight AI: method, results and limits

Educational project. Nothing here is financial advice. Every number is produced by `python -m ml.train`
and stored in `artifacts/`; the same numbers are shown in the admin **Model Lab** and in
[`notebooks/model_report.ipynb`](../notebooks/model_report.ipynb) (rebuild it with `python scripts/build_report_notebook.py`).

## 1. What the app does

A private workspace that turns a person's own transactions into decisions they can trace back to data:

| Question | Feature | Method |
|---|---|---|
| Can I afford this? | Risk Score, Should I Buy This? | Calibrated classifier; four affordability checks ([BUY_ADVISOR.md](BUY_ADVISOR.md)) |
| Where does my money go? | Spending Profile, Smart Categorization, Unusual Transactions | Population clusters; text classifier; Isolation Forest |
| How do I reach my goal? | Goals, Budget Helper, Money Rules | A* search; constraint satisfaction; rule engine |

## 2. Data

| Dataset | Used for | Size | Licence |
|---|---|---|---|
| UCI Default of Credit Card Clients (Taiwan, 2005) | Risk Score, spending segments | 30,000 people, 22.1% defaulted | CC BY 4.0 |
| PKDD'99 Financial (Berka; Czech bank, 1993 to 1998) | Account-level segments (research view) | 4,500 accounts | Public research data, cited |
| US Bank Transaction Categories v2 (synthetic) | Categoriser training | 64,000 descriptions | MIT |
| MoneyData (one UK customer, 2015 to 2022) | Categoriser real-ledger test | 3,797 usable rows | CC BY 4.0 |
| PersonaLedger identity-theft benchmark (synthetic) | Unusual-spend evaluation | about 34,500 simulated users | CC BY 4.0 |

Sex and marital status are removed before modelling. Details and citations: [DATASETS.md](DATASETS.md).

## 3. Method

**Rules that apply throughout:** the test set is chosen once and its IDs are saved; every fitted step (imputing,
clipping, scaling, encoding) is inside one pipeline, so each cross-validation fold learns only from its own training rows;
model choices use the training rows only.

### Risk Score (`ml/risk.py`)
- Money amounts are expressed as a share of the credit limit, so any currency works.
- Fourteen candidates compared by 5-fold stratified cross-validation repeated 3 times: dummy, logistic regression, KNN,
  decision tree, naive Bayes, RBF SVM (fitted on a 4,000-row sample per fold), random forest, gradient boosting, soft voting,
  stacking, an MLP with early stopping, and three tuned versions (grid, random and Optuna search, each on 3-fold CV of the training rows).
- Friedman test and Nemenyi critical difference on the per-fold ROC-AUC.
- Ablation: do cluster-distance features help more than distances to random points?
- The best model by cross-validation is calibrated (isotonic) and its decision threshold is placed where expected cost is lowest,
  with a missed default costing five times a false alarm.
- The locked 20% test split is then scored in one pass for every model. SHAP (model-agnostic permutation explainer) and
  permutation importance are computed for every model.

### Spending segments (`ml/clustering.py`)
K-Means, agglomerative (Ward), Gaussian mixture and DBSCAN, scored by silhouette, Calinski-Harabasz and Davies-Bouldin.
The final model is K-Means or GMM, whichever has the higher silhouette. Default rate describes each segment but is never used to build it.

### Smart Categorization (`ml/categorizer.py`)
TF-IDF on words and characters with a linear classifier. Synthetic descriptions are split by merchant so no merchant is on both sides.
The real ledger is also split by merchant: one half is used to learn from (and to choose how much to lean on it, by grouped
cross-validation); the other half is scored once. In the app a person's own earlier categories for the same merchant take priority.

### Unusual spend (`ml/anomaly.py`)
An Isolation Forest is fitted on one person's own history when they open the page. Features use only what a ledger has
(amount, merchant, category, date): amount relative to usual, how rare the merchant and category are, whether the merchant appears once,
and the gaps before and after the payment. Settings and the flag threshold are chosen on tuning users; scores are reported on separate evaluation users.

## 4. Results

### Risk Score (6,000 locked test people)

| Model | CV ROC-AUC (mean ± std) | Test ROC-AUC |
|---|---|---|
| **Stacking (chosen)** | **0.781 ± 0.008** | 0.773 |
| Soft voting | 0.780 ± 0.008 | 0.772 |
| Gradient boosting (Optuna) | 0.780 ± 0.007 | 0.776 |
| Random forest (random search) | 0.780 ± 0.008 | 0.772 |
| MLP | 0.771 ± 0.007 | 0.764 |
| KNN | 0.766 ± 0.007 | 0.760 |
| Logistic regression (grid) | 0.755 ± 0.009 | 0.744 |
| RBF SVM | 0.731 ± 0.010 | 0.721 |
| Naive Bayes | 0.721 ± 0.013 | 0.709 |
| Dummy | 0.500 | 0.500 |

Final calibrated model on the test split: ROC-AUC **0.774**, PR-AUC 0.558, Brier 0.135. At the warning line (0.17):
recall 0.72, precision 0.39, F1 0.51, balanced accuracy 0.70.

- Friedman p < 0.001. The best four ensembles are statistically indistinguishable from one another (Nemenyi critical difference 5.1 mean ranks).
  Logistic regression, KNN, decision tree, SVM and naive Bayes are clearly worse.
- Ablation: cluster-distance features lifted logistic regression from 0.755 to 0.764, but random-anchor features also lifted it to 0.760, so
  most of the gain is not about clusters. They did not help gradient boosting (0.780 to 0.779).
- Most influential inputs (SHAP, final model): latest repayment status, longest delay, number of late months.
- Context: the proposal cites a LightGBM at ROC-AUC 0.867 on a different bank's data. That is not a target for this dataset. Every strong model here lands
  near 0.78 whatever its type or tuning, which suggests the dataset itself caps what is achievable, so more tuning is unlikely to add much.

### Spending segments

| Segment | Share | Missed next payment |
|---|---|---|
| Pays down fast | 33% | 17% |
| Pays the minimum | 37% | 15% |
| Balance growing | 19% | 21% |
| Behind on payments | 11% | **62%** |

K-Means, 4 segments, silhouette 0.358, bootstrap stability (ARI) 0.99. DBSCAN finds one dense cluster and is not usable here.
The Berka accounts split into three segments (silhouette 0.26); the smallest, "Overdraft-prone" (6% of accounts), had a bad-loan rate of 95%
against 8% and 0% for the others. This is shown in the Model Lab and is not applied to a user's ledger, because its bank-specific codes have no clean equivalent there.

### Smart Categorization

| Test | Accuracy | Macro F1 |
|---|---|---|
| Synthetic, merchants never seen | 90.5% | 0.886 |
| Real UK ledger, merchants never seen (2,071 rows) | **65.9%** | 0.521 |
| Same real rows, before learning from half the real ledger | 58.3% | 0.420 |

Confidence is meaningful: where the model is at least 70% confident it is right 87.6% of the time (68% of rows), at 90% confident 89.3% (64% of rows).
Many real errors come from labelling differences (for example the real data files bank fees under "Bills"), not only from the model.

### Unusual spend (2,100 simulated evaluation users, 1.2% of payments injected)

| Method | ROC-AUC | Precision | Recall |
|---|---|---|---|
| Isolation Forest | **0.666** | 2.2% | 3.7% |
| Amount-only rule | 0.477 | 1.8% | 3.0% |

Injected payments have ordinary amounts, so an amount rule is no better than chance; novelty of merchant and category carries the signal.
This is a **weak detector**: at a 2% flag rate it finds under 4% of the injected payments. The page says so.

## 5. Limits

- The datasets only approximate a personal ledger. The credit data is from 2005 Taiwan; MoneyData is one person; Berka is 1990s Czech accounts.
- Anomaly results are on injected anomalies in synthetic data and describe the method, not real fraud detection.
- The full training pipeline was run twice. Between the runs only the way explanations are computed changed, and no choice depended on test results.
  Small run-to-run differences (third decimal place, and the warning line moving from 0.18 to 0.17) remain, so quote numbers to two or three digits.
- CV folds share training rows, so the statistical tests are indicative.
- The Buy Advisor limits are rules of thumb awaiting team sign-off.
- Risk Score estimates a chance for a population like the training data. It says nothing certain about one person.

## 6. Reproduce

```powershell
python -m ml.train                         # about 30 minutes on a 12-core laptop
python scripts/build_report_notebook.py    # rebuilds the notebook from artifacts/
```

Download the MoneyData file by hand if the script is refused (see README), and run `python scripts/export_berka.py` once for the Berka segments.
