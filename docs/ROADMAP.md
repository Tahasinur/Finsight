# Roadmap and status

The one place to see how far FinSight AI has come and what to pick up next.
What changed in each push is in [CHANGELOG.md](CHANGELOG.md); method and results are in [REPORT.md](REPORT.md).

**Last updated:** 2026-12-11

**Status:** ✅ Done · 🔄 In progress · 👀 Waiting for review or sign-off · ⬜ To do · ⚠️ Done with a known weakness

## At a glance

Phases follow the project proposal.

| Phase | Scope | Done | Status |
|---|---|---|---|
| A. Data | Loaders, features, locked split, preprocessing, leakage test | 5 / 5 | ✅ |
| B. Clusters | Four algorithms, validity indices, PCA views, segments | 4 / 4 | ✅ |
| C. Models | Baselines, ensembles and MLP, categoriser, anomaly flag, tuning | 5 / 5 | ⚠️ anomaly flag is weak |
| D. Evaluate | Test metrics, curves, statistical tests, ablation, SHAP | 5 / 5 | ✅ |
| E. API | Routers, cookie sessions, services layer, bug fixes, rename | 5 / 5 | ✅ |
| F. Web app | React app, every tool, Model Lab, retire Streamlit, report | 5 / 5 | ✅ |

**Overall: all 29 proposal items are done.** Open work is review, real-device testing and the ideas in "Next work".

## Waiting for review

| Item | Where | Needed from the team |
|---|---|---|
| 👀 Everything on this branch | Branch `feature/ml-models-and-responsive` | Run it, review it, then decide where to merge. It is **not** merged into `main`. |
| 👀 New navigation, design and wording | Run the app | Try it on your own screen and phone; say what still feels wrong |
| 👀 Buy Advisor limits | [BUY_ADVISOR.md](BUY_ADVISOR.md) | Confirm or change each limit (T4) |

## Model scorecard

| Model | Result | Verdict |
|---|---|---|
| Risk Score | Test ROC-AUC 0.774 | ✅ At the ceiling every model reaches on this dataset |
| Spending segments | 4 segments; "Behind on payments" 62% defaulted vs 15 to 21% | ✅ |
| Categoriser | Real ledger, unseen merchants 65.9% (58.3% before learning from real rows) | ⚠️ Moderate |
| Unusual spend | ROC-AUC 0.666 (was 0.555) | ⚠️ Weak; stated on the page |

## Added after the proposal

| Item | Status |
|---|---|
| Menu grouped into areas with tabs; bottom bar on phones | ✅ |
| New logo, colours, typography and sign-in page | ✅ |
| Account menu and Activity history | ✅ |
| Faster ledger, unusual-activity and spending requests | ✅ |
| Blank screen when switching pages | ✅ Fixed |
| PDF reports of every result | ✅ |
| Themed, animated headers on every page | 👀 Try it and say what still needs work |
| Landing page, dashboard panel and animation | 👀 Try it and say what still needs work |
| Forgotten-password flow | Not planned for now (team decision) |

## Proposal checklist

### A. Data
- ✅ Dataset loaders (UCI, categories, anomaly benchmark, Berka export script)
- ✅ Features · ✅ Locked 80/20 split · ✅ Preprocessing inside the pipeline · ✅ Leakage test

### B. Clusters
- ✅ K-Means, Agglomerative, GMM, DBSCAN · ✅ Three validity indices
- ✅ PCA views (shown in the Model Lab) · ✅ Named segments (UCI card holders and Berka accounts)

### C. Models
- ✅ Baselines: dummy, logistic regression, KNN, decision tree, naive Bayes, SVM
- ✅ Random forest, boosting, voting, stacking, MLP · ✅ Description categoriser
- ⚠️ Anomaly flag · ✅ Grid, random and Optuna search

### D. Evaluate
- ✅ Test metrics, calibration and cost threshold · ✅ ROC, precision-recall and calibration curves
- ✅ Friedman and Nemenyi tests · ✅ Cluster-feature ablation · ✅ SHAP and permutation importance for every model

### E. API
- ✅ FastAPI routers · ✅ Server-side sessions · ✅ Services layer · ✅ Bug fixes · ✅ FinSight rename

### F. Web app
- ✅ React and Vite app · ✅ Every tool in the sidebar · ✅ Model Lab · ✅ Streamlit retired · ✅ Report and notebook

## Task board

Pick a task, put your name in **Owner** and set it to 🔄 in your first commit.

### First round (from the earlier roadmap)

| ID | Task | Status | Outcome |
|---|---|---|---|
| T1 | Remove database, picture and cache files from git | ✅ | No longer tracked. They remain in older commits; see T16 |
| T2 | Improve unusual spend | ✅ | ROC-AUC 0.555 to 0.666 with merchant-novelty and gap features; still weak |
| T3 | Report and notebook | ✅ | [REPORT.md](REPORT.md), `notebooks/model_report.ipynb` (runs top to bottom) |
| T4 | Review Buy Advisor limits | 👀 | Named constants and written rationale; needs team sign-off |
| T5 | Test on real phones and tablets | ⬜ | Needs a person with the devices; browser-width checks pass |
| T6 | SHAP for every model | ✅ | All 14 models, same explainer |
| T7 | Retire Streamlit | ✅ | Removed; still on branch `FinSight_streamlit` |
| T8 | Clustering figures in the Model Lab | ✅ | Plus the planning-tool statistics tab |
| T9 | Improve the categoriser on real ledgers | ✅ | 58.3% to 65.9% on unseen merchants; a person's own history is used first |
| T10 | Continuous integration | ✅ | `.github/workflows/ci.yml` runs on pull requests; not yet run on GitHub, see T18 |
| T11 | Frontend tests | ✅ | 7 tests (sign-in, add transaction, risk score) |
| T12 | Berka segments | ✅ | Exported and clustered; shown in the Model Lab, not applied to user ledgers |
| T13 | Deployment guide | ✅ | [DEPLOYMENT.md](DEPLOYMENT.md) |
| T14 | More roles (advisor, support, household) | ⬜ | See "Future work" in the README |

### Next work

| ID | Task | Done when | Owner | Status |
|---|---|---|---|---|
| T15 | Update the proposal deck with real results | Slides show the scorecard above and the limits | | ⬜ |
| T16 | Decide on rewriting history to remove the committed database | Team decision recorded; if yes, history rewritten and everyone re-clones | | ⬜ |
| T17 | Improve the unusual-spend detector further | Beats 0.67 without data a ledger lacks (time of day, card present), or the ceiling is explained | | ⬜ |
| T18 | Open a pull request and fix whatever CI finds | CI green on GitHub | | ⬜ |
| T19 | Accessibility check | Every page usable by keyboard; screen-reader pass on forms and tables | | ⬜ |
| T20 | Let people correct a suggested category and learn from it | Corrections saved per account and used next time | | ⬜ |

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

1. `pytest tests/` passes, and `npm test` and `npm run build` pass in `frontend/`.
2. Add an entry to [CHANGELOG.md](CHANGELOG.md).
3. Update this file: task status, scorecard, phase counts, "Last updated".
4. Work on a branch. Do not push to or merge into `main` without the team agreeing.

Never commit databases, datasets, `artifacts/` or secrets.

### Limits we state openly

- The datasets only approximate a personal ledger, and the real ones are old or narrow.
- Anomaly flags are tested on injected anomalies in synthetic data.
- The demo ledger covers only four months.
- Educational guidance, not financial advice.
