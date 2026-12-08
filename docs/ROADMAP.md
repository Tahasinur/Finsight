# Roadmap and status

The one place to see how far FinSight AI has come and what to pick up next.
Details of each change are in [CHANGELOG.md](CHANGELOG.md).

**Last updated:** 2026-12-08

**Status:** ✅ Done · 🔄 In progress · 👀 In review · ⬜ To do · ⚠️ Done with a known weakness

## At a glance

Phases follow the project proposal.

| Phase | Scope | Done | Status |
|---|---|---|---|
| A. Data | Loaders, features, locked split, preprocessing, leakage test | 5 / 5 | ✅ |
| B. Clusters | Four algorithms, validity indices, PCA views, segments | 4 / 4 | ✅ |
| C. Models | Baselines, ensembles and MLP, categoriser, anomaly flag, tuning | 5 / 5 | ⚠️ anomaly flag is weak |
| D. Evaluate | Test metrics, curves, statistical tests, ablation, SHAP | 4 / 5 | 🔄 SHAP covers one model |
| E. API | Routers, cookie sessions, services layer, bug fixes, rename | 5 / 5 | ✅ |
| F. Web app | React app, every tool, Model Lab, retire Streamlit, report | 3 / 5 | 🔄 |

**Overall: 26 of 29 proposal items done.**

## Waiting for review

| Item | Where | Needed from the team |
|---|---|---|
| 👀 Models in the app, responsive layout, fixes | Branch `feature/ml-models-and-responsive` | Run it, review it, then decide where to merge. It is **not** merged into `main`. |

## Proposal checklist

### A. Data
- ✅ Dataset loader (UCI, categories, anomaly benchmark; Berka loader written, data not exported)
- ✅ Features
- ✅ Locked 80/20 split
- ✅ Preprocessing inside the pipeline
- ✅ Leakage test

### B. Clusters
- ✅ K-Means, Agglomerative, GMM, DBSCAN
- ✅ Silhouette, Calinski-Harabasz, Davies-Bouldin
- ✅ PCA views (saved to `artifacts/clustering/figures/`, not yet shown in the app)
- ✅ Named segments

### C. Models
- ✅ Baselines: dummy, logistic regression, KNN, decision tree, naive Bayes, SVM
- ✅ Random forest, boosting, voting, stacking, MLP
- ✅ Description categoriser
- ⚠️ Anomaly flag (ROC-AUC 0.55)
- ✅ Grid, random and Optuna search

### D. Evaluate
- ✅ Test metrics, calibration and cost threshold
- ✅ ROC, precision-recall and calibration curves
- ✅ Friedman and Nemenyi tests
- ✅ Cluster-feature ablation
- 🔄 SHAP (tuned boosting model only; permutation importance covers every model)

### E. API
- ✅ FastAPI routers
- ✅ Server-side cookie sessions
- ✅ Services layer
- ✅ Bug fixes
- ✅ FinSight rename

### F. Web app
- ✅ React and Vite app
- ✅ Every tool in the sidebar
- ✅ Model Lab
- ⬜ Retire Streamlit
- ⬜ Report (and an updated notebook)

## Next work

Pick a task, put your name in **Owner** and set it to 🔄 in your first commit.

### Priority 1: before the final presentation

| ID | Task | Done when | Owner | Status |
|---|---|---|---|---|
| T1 | Remove the database, profile picture and `__pycache__` files from git | No user data or cache files are tracked; team has decided whether to rewrite history | | ⬜ |
| T2 | Improve the unusual-spend detector (`ml/anomaly.py`) | Clearly beats ROC-AUC 0.55 on evaluation users, or the report explains why it cannot | | ⬜ |
| T3 | Write the report and update the notebook | Method, results and limits written up; notebook runs top to bottom | | ⬜ |
| T4 | Review the Buy Advisor limits (`services/advisors.py`) | Team agrees on each limit and the reason is written down | | ⬜ |
| T5 | Test on real phones and tablets | Every page checked; problems filed or fixed | | ⬜ |

### Priority 2: finish the proposal

| ID | Task | Done when | Owner | Status |
|---|---|---|---|---|
| T6 | SHAP for every model | Model Lab shows it, or the proposal wording is changed | | ⬜ |
| T7 | Retire Streamlit (`app.py`, `pages/`, demo classifier) | Removed, with tests and README updated | | ⬜ |
| T8 | Show clustering figures in the Model Lab | PCA and centre views visible on the Segments tab | | ⬜ |

### Priority 3: quality and later ideas

| ID | Task | Done when | Owner | Status |
|---|---|---|---|---|
| T9 | Improve the categoriser on real ledgers | Real-ledger accuracy above 60% without training on that test set | | ⬜ |
| T10 | Continuous integration | Tests and frontend build run on every pull request | | ⬜ |
| T11 | Frontend tests | Sign-in, add transaction and risk score covered | | ⬜ |
| T12 | Ledger-based segments from the Berka data | Data exported with `scripts/export_berka.py` and a model trained | | ⬜ |
| T13 | Deployment guide | Secure cookies, secret key and backup steps documented | | ⬜ |
| T14 | More roles (advisor, support, household) | See "Future work" in the README | | ⬜ |

## How to work on this project

### Set up

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
cd frontend; npm install; cd ..
python -m ml.train        # roughly half an hour on a 12-core laptop
.\start.ps1               # http://127.0.0.1:8000
```

The training script downloads its datasets. If the MoneyData download is refused, see the README.
For the Model Lab, set `$env:FINSIGHT_ADMIN_EMAIL` to your email before `.\start.ps1`.

### Before you push

1. `pytest tests/` passes.
2. `npm run build` passes in `frontend/`.
3. Add an entry to [CHANGELOG.md](CHANGELOG.md).
4. Update this file: task status, phase counts, "Last updated".
5. Work on a branch. Do not push to or merge into `main` without the team agreeing.

Never commit databases, datasets, `artifacts/` or secrets.

### Limits we state openly

- The datasets only approximate a personal ledger, and the real ones are old or narrow.
- Anomaly flags are tested on injected anomalies in synthetic data.
- The demo ledger covers only four months.
- Educational guidance, not financial advice.
