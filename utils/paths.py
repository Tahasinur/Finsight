"""Filesystem locations shared by the auth store and the transaction store."""

from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[1] / "data"

# The local SQLite database for accounts, preferences, goals and transactions.
# It keeps its pre-rename filename for now: the file is tracked in git and
# existing accounts live in it. Renaming it (with a migration) is undecided;
# when decided, this is the only line to change.
AUTH_DB_FILENAME = "finwise_users.sqlite3"
AUTH_DB_PATH = DATA_DIR / AUTH_DB_FILENAME
