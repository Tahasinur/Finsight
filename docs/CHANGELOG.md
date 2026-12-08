# Changelog

What has changed in FinSight AI, newest first. Add an entry here with every push.
Current status and upcoming work are in [ROADMAP.md](ROADMAP.md).

## 2026-12-08 · Trained models in the app, responsive layout, fixes

Branch: `feature/ml-models-and-responsive` (based on `FinSight_React+FastApi`).

### New features

| Feature | Before | Now |
|---|---|---|
| Risk Score | Form only, no score | Calibrated probability of a missed card payment, risk band and the factors that moved it |
| Spending Profile | No segment | Segment learned from 24,000 card holders, assigned from your card history |
| Should I Buy This? | Classifier trained on labels from our own formula | Four visible affordability checks plus your Risk Score |
| Smart Categorization | No suggestions | Suggestions from the description, one-click apply, also used on CSV import |
| Unusual Transactions | Repeat-payment rule only | Isolation Forest flags on your own history, with the rule kept alongside |
| Model Lab (admin) | Metrics on synthetic data | Model comparison, curves, statistical tests, ablation, tuning and explanations |
| Sign-in | Signed cookie holding the user ID | Server-side sessions; sign-out and password change revoke them |

### New code

- `ml/train.py`: rebuilds every model and metric (`python -m ml.train`).
- `ml/risk.py`: baselines, ensembles, MLP, tuning (grid, random, Optuna), Friedman and Nemenyi tests, ablation, isotonic calibration, cost-based threshold, SHAP and permutation importance.
- `ml/categorizer.py`: TF-IDF text classifier with a merchant-grouped split.
- `ml/anomaly.py`: Isolation Forest features, settings and evaluation.
- `services/ml_models.py`: loads `artifacts/` and serves the app.
- `frontend/src/pages/ModelLab.tsx`, `frontend/src/routes.ts`.
- `start.ps1`: builds the app and serves it from one port.
- `tests/test_models_app.py`.

### Results of the first full training run

| Model | Result |
|---|---|
| Risk Score (stacking, calibrated) | Test ROC-AUC 0.774, PR-AUC 0.559, Brier 0.135; at the 0.18 warning line recall 0.66, precision 0.41 |
| Segments (K-Means, 4) | "Behind on payments" defaulted at 62%, the other three at 15 to 21% |
| Categoriser (linear SGD) | Unseen merchants 91% accuracy; real bank ledger 60% (87% where confidence is 70% or more) |
| Unusual spend (Isolation Forest) | ROC-AUC 0.55, recall 2%, precision 1.4%: **weak**, stated on the page |

Ablation: cluster-distance features moved logistic regression from 0.755 to 0.764 (random anchors: 0.760) and did not help gradient boosting.

### Design decisions to review

- Risk features express all money as a share of the credit limit, so any currency works. The source data is in New Taiwan dollars.
- The SVM is fitted on a 4,000-row sample to keep cross-validation affordable.
- The Buy Advisor limits (for example 20% of balance, 3 months of buffer) are team choices, not learned values.

### Speed and layout

- Page code and data load when a menu item is hovered or focused; visited pages stay cached.
- Models load at start-up; responses are compressed; built assets are cached by the browser.
- The API no longer imports Streamlit.
- Layouts adapt to phone, tablet and desktop; short tables become labelled rows on phones.
- Colours are unchanged. Gradients, shadows, dashed boxes and all-caps labels were removed.

### Fixed

- Sidebar labels wrapped onto a second line when selected.
- CSV import rejected the account's own custom categories.
- Any category name was accepted when adding or editing a transaction.
- Category names containing `/` could not be deleted.
- A badly formed email at sign-in was reported as "too many attempts".
- Budget Helper and Money Rules overwrote typed values after a run.
- The sidebar picture did not update after a new upload.
- "Clear all my data" also opened the default database when another one was configured.
- Admin "copy example" could clash with transaction IDs held by another account.
- Cards overflowed the screen on some phone and tablet widths.

### Upgrade notes

- Everyone has to sign in again (new session format).
- Run `pip install -r requirements.txt` (adds scipy, joblib, optuna, shap).
- Run `python -m ml.train` once. Without it the app runs and says which models are missing.

### Verification

- 130 automated tests pass; the frontend type-checks and builds.
- Pages checked in a desktop browser at 360, 768, 1024 and 1366 px widths. Not checked on physical devices.
- The legacy Streamlit app was not exercised by hand.
