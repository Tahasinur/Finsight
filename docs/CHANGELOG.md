# Changelog

What has changed in FinSight AI, newest first. Add an entry here with every push.
Current status and upcoming work are in [ROADMAP.md](ROADMAP.md).

## 2026-12-11 · Themed design on every page

- Every page opens with an animated, coloured header. Each area has its own accent and drawing: transactions (teal), insights (indigo), planning (green), account (violet), admin (slate).
- Navy side menu and bottom bar, tinted page background, coloured accents on cards, tables and buttons.
- Checked 17 signed-in pages at six widths (320 to 1920 px) in a desktop browser.

## 2026-12-11 · PDF reports, landing page and motion

### Added

- **PDF downloads** for risk score, purchase check, budget, goal plan and financial rules, from the result itself and from Activity history, plus a full report from the Financial brief. Built on the server from the saved result (`services/reports.py`); each account can only download its own.
- **Landing page** at `/` for visitors who are not signed in, with an animated hero, features and steps.
- **Dashboard panel** with a greeting, current balance and quick actions.
- Motion: pages and cards ease in, the drawing on the landing page animates, sections appear on scroll. All of it is switched off when the system asks for reduced motion.

### Changed

- The sign-in page has an animated brand panel and links back to the landing page.

### Verification

- 136 backend and 12 frontend tests pass.
- 20 pages checked at 320, 375, 768, 1024, 1366 and 1920 px, and 39 page switches by clicking, in a desktop browser. Not checked on physical devices.

## 2026-12-11 · Fix: blank screen after switching pages

- Moving from one page to another could leave a blank screen until reload. The app shell returned `window.scrollTo`'s result from an effect; recent Chrome returns a Promise there, and React crashed calling it as a cleanup. Introduced with the navigation redesign.
- A page that fails now shows a message with a Reload button instead of blanking the app, and a tab left open across a rebuild reloads itself once.
- `index.html` is served with `Cache-Control: no-cache`.
- Added tests that move between pages (11 frontend tests in total).

## 2026-12-11 · New navigation and visual design, activity history, speed

Branch: `feature/ml-models-and-responsive`.

### Navigation

The 16-item side menu is now a few areas, with related pages as tabs. Page addresses are unchanged, so old links work.

| Area | Pages |
|---|---|
| Overview | Overview |
| Transactions | Ledger, Categorization, Unusual activity, Data preparation |
| Insights | Risk score, Spending profile, Financial brief |
| Planning | Purchase check, Budget, Goals, Financial rules |
| Account (menu on your picture) | Profile, Settings, Activity history, Sign out |
| Admin | Console, Model Lab |

On phones and small tablets the areas sit in a bar along the bottom.

### Design and wording

- New logo (animates once on load) and favicon.
- Neutral greys with one blue for actions; green and red only for money in and out.
- The device's own interface font, so nothing is downloaded from Google Fonts.
- Redesigned sign-in page.
- Clearer page names: Purchase Check, Budget Planner, Financial Rules, Financial Brief, Unusual Activity, Data Preparation.

### Added

- **Activity history:** every saved risk score, purchase check, budget, goal plan and rule review, with filters.
- Long tables show 25 rows at a time.

### Speed (5,000-transaction account, local test)

| Request | Before | After |
|---|---|---|
| Transactions | 594 ms | about 100 ms |
| Spending profile (unchanged ledger) | 267 ms | 66 ms |
| Unusual activity | 998 ms | about 300 ms |

### Fixed

- Spending Profile failed with a technical error for a ledger with no income.

### Verification

- 134 backend tests and 9 frontend tests pass.
- 17 pages checked at 320, 360, 768, 1024, 1366 and 1920 px wide in a desktop browser. Not checked on physical devices.

## 2026-12-09 · Roadmap round: Streamlit retired, stronger models, tests, report

Branch: `feature/ml-models-and-responsive`. Status board: [ROADMAP.md](ROADMAP.md). Results: [REPORT.md](REPORT.md).

### Added

- **Report and notebook:** `docs/REPORT.md` and `notebooks/model_report.ipynb` (built from `artifacts/`, runs top to bottom).
- **Model Lab:** clustering pictures, a Berka account-segment view, SHAP for every risk model, planning-tool statistics, real-ledger numbers for the categoriser.
- **Categoriser:** learns from half of a real ledger; the other half, with unseen merchants, is the test. A person's own earlier categories are used first, both in suggestions and on CSV import.
- **Berka account segments** (`python scripts/export_berka.py`, then `python -m ml.train clusters`).
- **Frontend tests** (`npm test`, 7 tests) and a **CI workflow** (`.github/workflows/ci.yml`, runs on pull requests).
- `docs/DEPLOYMENT.md` and `docs/BUY_ADVISOR.md`. The Buy Advisor limits are now named constants.

### Changed

| Item | Before | After |
|---|---|---|
| Unusual spend, evaluation ROC-AUC | 0.555 | 0.666 (merchant-novelty and gap features); still weak |
| Categoriser, real ledger, unseen merchants | 58.3% | 65.9% |
| SHAP | one model | all 14 |

### Removed

- The Streamlit app (`app.py`, `pages/`, `.streamlit/`), the synthetic purchase classifier and the old demo notebook. The Streamlit version stays on branch `FinSight_streamlit`.
- `streamlit`, `plotly`, `portalocker` and `seaborn` from the requirements.
- The database, its profile picture and `__pycache__` files are no longer tracked. **If you pull this branch, git removes your local copy of `data/finwise_users.sqlite3` and the profile picture** if you had not changed them; copy them aside first if you want to keep those accounts. They remain in older commits (see roadmap T16).

### Fixed

- `scripts/export_berka.py` crashed on Windows when printing an arrow character.

### Verification

- 132 backend tests and 7 frontend tests pass; the frontend type-checks and builds.
- Full `python -m ml.train` run completed; the notebook ran top to bottom.
- The full pipeline was run twice; only the explanation step changed between runs. Numbers can differ in the third decimal.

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
