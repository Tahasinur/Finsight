# Running FinSight AI for other people

FinSight AI is built as a single local installation: one FastAPI process, one SQLite file and the
built React app. These notes cover running it on a laptop for a demo and on a small server.

## One-process run

```powershell
python -m ml.train          # once; writes artifacts/
cd frontend; npm ci; npm run build; cd ..
python -m uvicorn api.main:create_app --factory --port 8000
```

`start.ps1` does the build and the last command. FastAPI serves the built app and the API on the same port.

## Showing it on a phone on the same Wi-Fi

```powershell
python -m uvicorn api.main:create_app --factory --host 0.0.0.0 --port 8000
```

Open `http://<this computer's address>:8000` on the phone (`ipconfig` shows the IPv4 address).
Windows may ask to allow Python through the firewall; allow it for private networks only.
Everyone on that network can then reach the app, so stop it when the demo ends.

## Settings

| Variable | Purpose | Default |
|---|---|---|
| `FINSIGHT_SECRET_KEY` | Signs the session cookie | Random key kept in the git-ignored `.finsight_secret` |
| `FINSIGHT_DB_PATH` | SQLite file | `data/finwise_users.sqlite3` |
| `FINSIGHT_ARTIFACTS_DIR` | Trained models | `artifacts/` |
| `FINSIGHT_ADMIN_EMAIL` | Email that becomes an administrator when it signs in | none |
| `FINSIGHT_SECURE_COOKIES` | Set to `1` when served over HTTPS | off |

## Before real users

- Put the app behind HTTPS (a reverse proxy such as Caddy or nginx) and set `FINSIGHT_SECURE_COOKIES=1`.
- Set `FINSIGHT_SECRET_KEY` from a secret store instead of the local file.
- Keep the database outside the repository and back it up: copy the SQLite file while the app is stopped,
  or use `sqlite3 <db> ".backup <copy>"`.
- Sessions live in the database (`user_sessions`). Deleting a row signs that device out.
- Accounts are local to the installation and there is no email-based password reset. An administrator cannot read other people's transactions.
- Run behind a single worker process: sign-in rate limiting and model caches are per process.
- Model files are loaded with `joblib`, which can run code from a file. Only load artifacts produced by `python -m ml.train` on a machine you trust.

## Limits

- SQLite suits one process and a handful of users, not a busy public service.
- No bank connection exists; balances and card history are typed in by the person.
- The models are educational and trained on public datasets that only approximate a personal ledger.
