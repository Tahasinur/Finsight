# FinSight AI

FinSight AI is a university AI laboratory project for personal finance workflows. It includes local accounts, per-account ledgers, data processing, a dashboard, a Risk Score model, spending segments, description categorisation, unusual-spend flags, an affordability check, a CSP budget optimizer, an IF-THEN rule engine, A* goal planning and an admin Model Lab.

**Team:** [docs/ROADMAP.md](docs/ROADMAP.md) has the status and next tasks, [docs/CHANGELOG.md](docs/CHANGELOG.md) what changed, [docs/REPORT.md](docs/REPORT.md) the method and results, [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) how to run it for other people and [docs/BUY_ADVISOR.md](docs/BUY_ADVISOR.md) how a purchase verdict is decided.

## Run locally

Python 3.10 or newer and Node.js 20 or newer are required.

FinSight now runs as a FastAPI backend (`api/`) with a React frontend (`frontend/`: React + Vite + TypeScript, React Router, TanStack Query, Recharts, CSS modules). Business logic shared by both lives in `services/`. The earlier Streamlit app was retired; it is kept on the `FinSight_streamlit` branch.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
cd frontend; npm install; cd ..
```

Train the models once (writes the git-ignored `artifacts/` folder; datasets are downloaded into `data/raw/`):

```powershell
python -m ml.train
```

This builds the Risk Score model, the spending segments, the description classifier and the unusual-spend settings, plus every metric the admin Model Lab shows. Without it the app still runs and says which models are not trained. If the MoneyData download is refused, save it from https://data.mendeley.com/datasets/dnxtg6n4rv in a browser as `data/raw/moneydata_open_bank_transactions.xlsx` and run `python -m ml.train categorizer`.

Quickest way to run it (builds the app and serves everything from http://127.0.0.1:8000):

```powershell
.\start.ps1
```

Development, in two terminals:

```powershell
python -m uvicorn api.main:create_app --factory --port 8000
```

```powershell
cd frontend; npm run dev
```

Open http://localhost:5173. Vite proxies `/api` to the API on port 8000.

Single server: run `npm run build` in `frontend/`, then start uvicorn as above and open http://localhost:8000. The API serves `frontend/dist` when it exists.

Configuration:

- `FINSIGHT_SECRET_KEY` signs the session cookie. Without it, a random key is created once in the git-ignored `.finsight_secret` file.
- `FINSIGHT_DB_PATH` overrides the SQLite database (default: `utils/paths.py`).


To run the automated test suite:

```powershell
pytest tests/ -v
```

Frontend tests and type-check: `cd frontend; npm test; npm run typecheck`.

To bootstrap an administrator, set `FINSIGHT_ADMIN_EMAIL` before registering that email, for example `$env:FINSIGHT_ADMIN_EMAIL = 'admin@example.com'` in PowerShell. Public registration cannot choose an admin role.

On macOS or Linux, activate the environment with `source .venv/bin/activate`.

## App pages

The menu shows a few areas; related pages are tabs inside them (`frontend/src/nav.ts`). On phones the areas are a bottom bar. Each page lives at `/<slug>`; old `?nav=<slug>` links redirect there.

| Area | Page | Slug | What it does |
|---|---|---|---|
| Overview | Overview | `overview` | Balance, income, spending and goals, with a Month / 30 days / Year switch |
| Transactions | Ledger | `transactions` | Add, edit, delete, import and export |
| Transactions | Categorization | `categorize` | Suggestions from descriptions; also used on CSV import |
| Transactions | Unusual activity | `unusual` | Isolation Forest on your own payments, plus a repeat-payment rule |
| Transactions | Data preparation | `data` | Imputation, encoding, scaling and monthly features |
| Insights | Risk score | `risk` | Calibrated chance of a missed card payment, with reasons |
| Insights | Spending profile | `spending` | Segment from your card history; month-by-month pattern |
| Insights | Financial brief | `ai` | Summary of your latest results |
| Planning | Purchase check | `buy` | Affordability checks plus your risk score |
| Planning | Budget | `budget` | CSP budget search |
| Planning | Goals | `goals` | A* savings planner |
| Planning | Financial rules | `rules` | Rule engine |
| Account menu | Profile, Settings, Activity history | `profile`, `settings`, `history` | Account, preferences and past results |
| Signed out | Landing page | `/` | Product overview with sign-in and sign-up |
| Every result | PDF report | `/api/reports/...` | Download from the result, Activity history or Financial brief |
| Admin | Console, Model Lab | `admin`, `model-evaluation` | Administrators only |

The SQLite database location is set once in `utils/paths.py` (`AUTH_DB_FILENAME`).

## Project layout

- `api/`: FastAPI app factory (`api.main:create_app`), server-side cookie sessions and routers for auth, account, transactions, insights, planning and admin.
- `ml/`: Dataset loaders and training; `python -m ml.train` writes `artifacts/`.
- `services/`: Framework-free logic used by the API (ledger summaries, CSV mapping, advisors, model loading).
- `frontend/`: React single-page app; `npm run dev`, `npm run build`, `npm run typecheck`.
- `utils/auth.py`: SQLite user stores, PBKDF2 password hashing, brute-force rate-limiting, custom category management, rule thresholds, and user data export/cleanup.
- `utils/data_loader.py`: SQLite transaction storage, ACID persistence, CSV normalization, smart column mapping, and legacy CSV migration.
- `utils/calculations.py`: Financial summaries, monthly cash flow, category aggregations, and deterministic transaction fingerprinting.
- `models/preprocessing.py`: Reusable imputation, categorical encoding, MinMax scaling, and feature engineering.
- `models/spending_clustering.py`: Three-cluster K-Means model over monthly financial features with centroid ranking.
- `models/purchase_impact.py`: Goal-impact arithmetic for the purchase check.
- `models/budget_csp.py`: Backtracking, forward checking, and MRV budget search with branch-and-bound pruning.
- `models/rule_engine.py`: Explainable rule engine with configurable `RuleThresholds`.
- `models/goal_astar.py`: A* monthly savings planner with an admissible heuristic and lifestyle disruption penalties.
- `tests/`: End-to-end unit and integration tests covering auth, CSP budget solver, A* goal planner, CSV mapping, SQLite CRUD, and migration.
- `data/finwise_users.sqlite3`: Local SQLite database storing users, preferences, goals, transactions, custom categories, login attempts, and analysis runs.
- `data/profile_images/<user-id>.webp`: Resized local profile image for each account.
- `data/transactions.csv`: Included example ledger, copied into an account only when the user explicitly chooses the demo-data action.
- `data/sample_data.csv`: Compact CSV example for upload testing.

## Transaction data & SQLite Storage

User transactions are stored directly in SQLite (`transactions` table) with ACID transaction guarantees, eliminating multi-tab race conditions and file-locking bottlenecks:
- Schema: `transactions(transaction_id, user_id, date, type, category, amount, description, created_at)`
- Automated startup migration (`migrate_existing_csv_ledgers`): On launch, any legacy `user_data/<user_id>/transactions.csv` ledgers are imported into SQLite and backed up as `transactions.csv.migrated`.
- Custom Categories: Users can define custom income and expense categories in Settings, which integrate seamlessly into transaction management, filtering, and budget targets.
- Flexible CSV Import: Column mapping and amount polarity auto-inference support arbitrary bank statement exports.

Supported base income categories are Salary, Freelance, Investment, Gift, Loan, and Debt Repaid. Supported base expense categories are Housing, Food, Transportation, Entertainment, Health, and Education, expandable via custom user categories.

## Algorithms and evaluation

- Risk Score is chosen by repeated stratified cross-validation among baselines, ensembles and an MLP, then calibrated (`ml/risk.py`). Results are in the Model Lab and `docs/CHANGELOG.md`.
- The categoriser is a TF-IDF text classifier; unusual spend uses an Isolation Forest (weak in testing).
- "Should I Buy This?" gives Strong Yes, Cautious Yes, Better Wait or No from visible affordability checks and the Risk Score.
- Spending analysis fits K-Means with three clusters on monthly transaction features. Profile names are ranked from the fitted cluster centroids and are relative to the user's history.
- Budget optimization searches discrete target allocations using recursive backtracking, forward checking, MRV, and branch-and-bound.
- Goal planning uses A* over monthly savings states with an admissible heuristic.
- Rule recommendations evaluate configurable thresholds (`RuleThresholds`), editable directly by users in Settings.

## Limitations

- Model outputs are educational demonstrations, not validated for real-world financial decisions or financial advice.
- The sample ledger covers four months. More history is needed for reliable behavioral clustering or silhouette evaluation.
- Emergency reserve balances, debt payments, opening bank balances, and goal savings are not reliably identifiable from raw transactions; related page inputs must be entered by the user.
- Monthly burn rate extrapolates the trailing seven-calendar-day average through the latest recorded transaction date.
- Planning results are saved per account and flagged as stale when the ledger changes.

## Future work: more stakeholder roles

FinSight has two roles today: `user` (a personal account) and `admin` (Admin Console and Model Lab). Other stakeholders are planned but not built:

| Role | What it would allow |
|---|---|
| Financial advisor | Read-only access to the ledgers and plans of clients who invite them, with notes on them |
| Data scientist / model owner | Model Lab, datasets and model status, without user management or access to people's ledgers |
| Support / operator | Account lookup, lockouts and password resets, without seeing financial data |
| Household / shared account | Several people sharing one ledger and its goals, each with their own login |

Adding one means widening the role constraint in `utils/auth.py` (`role IN ('user', 'admin')`), adding a matching access check in `api/deps.py`, and adding its sidebar section in `frontend/src/nav.ts`.

## Security, Accounts and privacy

- Accounts are local to this application installation. Passwords are stored as salted PBKDF2-HMAC-SHA256 hashes (310,000 iterations).
- Brute-Force Rate Limiting: 5 consecutive failed login attempts lock the account for 5 minutes, tracked in `login_attempts`. Successful logins clear failed attempts.
- Sessions are stored server-side behind an HttpOnly cookie. Signing out ends the session; changing the password ends the other ones.
- Data Ownership: Users can export all account data (profile, goals, preferences, transactions) as a single ZIP archive, or clear all financial records while retaining account credentials.
- Admins see account summaries and model metrics, not other users' individual transactions.
