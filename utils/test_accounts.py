"""Local test accounts that are recreated every time the API starts.

A developer lists accounts in a git-ignored JSON file (``LOCAL_TEST_ACCOUNTS.json`` in the repo root):

    [{"email": "qa.tester@finsight.test", "display_name": "QA Tester",
      "password": "...", "sample_transactions": true}]

On startup each listed account is created if it is missing, and an account that asks for
``sample_transactions`` gets a generated ledger whenever it has no transactions at all, so a lost
or reset database comes back usable. Deployments do not have the file, so nothing happens there.
"""

from __future__ import annotations

import json
import random
from datetime import date, timedelta
from pathlib import Path

from utils.auth import _connect, _normalize_email, register_user
from utils.data_loader import add_transaction
from utils.paths import AUTH_DB_PATH


def ensure_local_test_accounts(
    accounts_file: str | Path,
    db_path: str | Path = AUTH_DB_PATH,
    today: date | None = None,
) -> list[str]:
    """Create missing test accounts and fill empty sample ledgers. Returns the emails it changed."""
    path = Path(accounts_file)
    if not path.is_file():
        return []
    today = today or date.today()
    changed: list[str] = []
    for account in json.loads(path.read_text(encoding="utf-8")):
        email, display_name, password = account["email"], account["display_name"], account["password"]
        user_id = _user_id_for(email, db_path)
        if user_id is None:
            user_id = register_user(email, display_name, password, db_path)["user_id"]
            changed.append(email)
        else:
            _reconcile_existing_account(user_id, account, db_path)
        if account.get("sample_transactions") and _transaction_count(user_id, db_path) == 0:
            for transaction in sample_ledger(today):
                add_transaction(transaction, user_id=user_id, db_path=db_path)
            if email not in changed:
                changed.append(email)
    return changed


def _reconcile_existing_account(user_id: str, account: dict, db_path: str | Path) -> None:
    """The account is already in the database. Decide what keeps it consistent across relaunches."""
    # TODO(human)


def sample_ledger(today: date, months: int = 6) -> list[dict]:
    """About six months of plausible income and spending ending today, the same for a given date."""
    rng = random.Random(f"finsight-sample-{today.isoformat()}")
    first_month = _shift_month(today.replace(day=1), -(months - 1))
    rows: list[dict] = []

    def add(day: date, kind: str, category: str, amount: float, description: str) -> None:
        if day <= today:
            rows.append({"date": day, "type": kind, "category": category, "amount": round(amount, 2), "description": description})

    for index in range(months):
        month = _shift_month(first_month, index)
        add(month, "income", "Salary", 3200, "Monthly salary")
        add(month, "expense", "Housing", 1150, "Apartment rent")
        add(month + timedelta(days=4), "expense", "Housing", rng.uniform(70, 110), "Electricity and water bill")
        add(month + timedelta(days=9), "expense", "Health", 45, "Gym membership")
        if index % 2 == 1:
            add(month + timedelta(days=14), "income", "Freelance", rng.uniform(300, 650), "Freelance design project")
        for week in range(4):
            add(month + timedelta(days=2 + week * 7), "expense", "Food", rng.uniform(55, 115), "Weekly groceries")
            add(month + timedelta(days=5 + week * 7), "expense", "Transportation", rng.uniform(15, 40), "Fuel and transit")
        for _ in range(rng.randint(2, 4)):
            add(month + timedelta(days=rng.randint(0, 27)), "expense", "Food", rng.uniform(12, 45), "Restaurant meal")
        add(month + timedelta(days=rng.randint(10, 25)), "expense", "Entertainment", rng.uniform(20, 90), "Cinema and streaming")
        if index == months - 3:
            add(month + timedelta(days=18), "expense", "Education", 129, "Online course")
            add(month + timedelta(days=20), "expense", "Entertainment", 420, "Concert tickets")
    return rows


def _shift_month(first_of_month: date, offset: int) -> date:
    total = first_of_month.year * 12 + first_of_month.month - 1 + offset
    return date(total // 12, total % 12 + 1, 1)


def _user_id_for(email: str, db_path: str | Path) -> str | None:
    with _connect(Path(db_path)) as connection:
        row = connection.execute("SELECT user_id FROM users WHERE email = ?", (_normalize_email(email),)).fetchone()
    return row["user_id"] if row else None


def _transaction_count(user_id: str, db_path: str | Path) -> int:
    with _connect(Path(db_path)) as connection:
        return connection.execute("SELECT COUNT(*) FROM transactions WHERE user_id = ?", (user_id,)).fetchone()[0]
