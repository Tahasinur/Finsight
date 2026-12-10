"""Local test accounts recreated on API startup."""

import json
from datetime import date

from utils.auth import authenticate_user, initialize_auth_store
from utils.test_accounts import ensure_local_test_accounts, sample_ledger, _transaction_count, _user_id_for

TODAY = date(2026, 12, 10)
ACCOUNT = {"email": "qa@finsight.test", "display_name": "QA", "password": "a-long-test-pass", "sample_transactions": True}


def _setup(tmp_path, accounts):
    db = tmp_path / "users.sqlite3"
    initialize_auth_store(db)
    seed = tmp_path / "accounts.json"
    seed.write_text(json.dumps(accounts), encoding="utf-8")
    return db, seed


def test_missing_file_does_nothing(tmp_path):
    db = tmp_path / "users.sqlite3"
    initialize_auth_store(db)
    assert ensure_local_test_accounts(tmp_path / "absent.json", db, TODAY) == []


def test_creates_account_and_sample_ledger(tmp_path):
    db, seed = _setup(tmp_path, [ACCOUNT])
    assert ensure_local_test_accounts(seed, db, TODAY) == [ACCOUNT["email"]]
    assert authenticate_user(ACCOUNT["email"], ACCOUNT["password"], db) is not None
    user_id = _user_id_for(ACCOUNT["email"], db)
    assert _transaction_count(user_id, db) == len(sample_ledger(TODAY)) > 0


def test_relaunch_keeps_existing_ledger(tmp_path):
    db, seed = _setup(tmp_path, [ACCOUNT])
    ensure_local_test_accounts(seed, db, TODAY)
    user_id = _user_id_for(ACCOUNT["email"], db)
    before = _transaction_count(user_id, db)
    assert ensure_local_test_accounts(seed, db, TODAY) == []
    assert _transaction_count(user_id, db) == before


def test_no_sample_ledger_unless_asked(tmp_path):
    plain = dict(ACCOUNT, sample_transactions=False)
    db, seed = _setup(tmp_path, [plain])
    ensure_local_test_accounts(seed, db, TODAY)
    assert _transaction_count(_user_id_for(plain["email"], db), db) == 0


def test_sample_ledger_is_stable_and_never_in_the_future():
    rows = sample_ledger(TODAY)
    assert rows == sample_ledger(TODAY)
    assert all(row["date"] <= TODAY for row in rows)
    assert {row["type"] for row in rows} == {"income", "expense"}
