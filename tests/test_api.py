"""End-to-end checks for the FastAPI backend against a throwaway database."""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from api.config import Settings
from api.main import create_app

PASSWORD = "correct-horse-battery"


@pytest.fixture()
def client(tmp_path):
    settings = Settings(db_path=tmp_path / "api_test.sqlite3", secret_key="test-secret", artifacts_dir=tmp_path / "artifacts")
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def _register(client: TestClient, email: str = "member@finsight.test") -> dict:
    response = client.post("/api/auth/register", json={"email": email, "display_name": "Test Member", "password": PASSWORD})
    assert response.status_code == 201, response.text
    return response.json()


def test_requires_sign_in(client):
    assert client.get("/api/overview").status_code == 401
    assert client.get("/api/auth/me").status_code == 401


def test_register_login_logout(client):
    user = _register(client)
    assert user["role"] == "user"
    assert client.get("/api/auth/me").json()["email"] == "member@finsight.test"
    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").status_code == 401
    assert client.post("/api/auth/login", json={"email": "member@finsight.test", "password": "wrong-password"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "member@finsight.test", "password": PASSWORD}).status_code == 200
    assert client.get("/api/auth/me").status_code == 200


def test_tampered_cookie_rejected(client):
    _register(client)
    client.cookies.set("finsight_session", "not-a-valid-token")
    assert client.get("/api/auth/me").status_code == 401


def test_empty_ledger_pages_render(client):
    _register(client)
    overview = client.get("/api/overview?period=Month").json()
    assert overview["ledger_rows"] == 0 and overview["savings_rate"] is None
    for path in [
        "/api/data/cleaning",
        "/api/insights/spending",
        "/api/insights/risk",
        "/api/insights/unusual",
        "/api/insights/categorization",
        "/api/plan/purchase",
        "/api/plan/budget",
        "/api/plan/rules",
        "/api/plan/goals",
        "/api/ai/brief",
        "/api/settings",
        "/api/profile",
    ]:
        assert client.get(path).status_code == 200, path


def test_transaction_crud_and_overview(client):
    _register(client)
    today = date.today()
    created = client.post(
        "/api/transactions",
        json={"date": today.isoformat(), "type": "income", "category": "Salary", "amount": 1000, "description": "Pay"},
    )
    assert created.status_code == 201
    tx_id = created.json()["transaction_id"]
    client.post("/api/transactions", json={"date": today.isoformat(), "type": "expense", "category": "Food", "amount": 250, "description": "Groceries"})
    overview = client.get("/api/overview?period=Month").json()
    assert overview["income"] == 1000 and overview["expenses"] == 250
    assert overview["savings_rate"] == pytest.approx(0.75)
    assert overview["spending"] == [{"category": "Food", "amount": 250.0}]

    updated = client.put(f"/api/transactions/{tx_id}", json={"date": today.isoformat(), "type": "income", "category": "Salary", "amount": 1200, "description": "Pay"})
    assert updated.status_code == 200
    assert client.get("/api/overview").json()["income"] == 1200
    assert client.delete(f"/api/transactions/{tx_id}").status_code == 204
    assert client.delete(f"/api/transactions/{tx_id}").status_code == 404
    assert len(client.get("/api/transactions").json()["transactions"]) == 1


def test_invalid_transaction_rejected(client):
    _register(client)
    response = client.post("/api/transactions", json={"date": "2026-01-01", "type": "expense", "category": "Food", "amount": -5, "description": "x"})
    assert response.status_code == 422


def test_mapped_csv_import(client):
    _register(client)
    csv = "Posted,Memo,Value\n2026-03-01,ACME PAYROLL,2500\n2026-03-02,City Grocer,-80.5\n"
    inspected = client.post("/api/transactions/import/inspect", files={"file": ("bank.csv", csv, "text/csv")}).json()
    assert inspected["standard"] is False and inspected["suggested"]["date"] == "Posted"
    imported = client.post(
        "/api/transactions/import",
        files={"file": ("bank.csv", csv, "text/csv")},
        data={
            "date_column": "Posted",
            "amount_column": "Value",
            "type_column": inspected["type_options"][0],
            "category_column": inspected["category_options"][0],
            "description_column": "Memo",
        },
    )
    assert imported.status_code == 200 and imported.json()["imported"] == 2
    rows = client.get("/api/transactions").json()["transactions"]
    assert {(r["type"], r["category"]) for r in rows} == {("income", "Salary"), ("expense", "Food")}


def test_demo_ledger_drives_planning_tools(client):
    _register(client)
    assert client.post("/api/settings/demo-data").json()["ledger_rows"] > 0

    spending = client.get("/api/insights/spending").json()
    assert spending["model_connected"] is False and spending["segment"] is None

    risk = client.post(
        "/api/insights/risk/features",
        json={"credit_limit": 1000, "history": [{"month": "Jan", "bill": 500, "paid": 500, "status": "Paid on time"}] * 6},
    ).json()
    assert risk["features"]["Latest utilisation"] == pytest.approx(0.5)

    assert client.post("/api/insights/categorization/suggest", json={"description": "TESCO"}).json()["suggestion"] is None

    budget_defaults = client.get("/api/plan/budget").json()["defaults"]
    budget = client.post("/api/plan/budget", json={"monthly_income": budget_defaults["monthly_income"] or 3000, "targets": {"housing": 500, "food": 200, "savings": 100}})
    assert budget.status_code == 200 and "feasible" in budget.json()["result"]

    rules = client.post("/api/plan/rules", json={"reserve_current": 0, "reserve_target": 1000, "debt_payment": 0})
    assert rules.status_code == 200 and rules.json()["rules"]

    goal = client.post(
        "/api/plan/goals",
        json={"goal_name": "Laptop", "target_amount": 1200, "current_savings": 200, "max_monthly_saving": 300, "deadline": (date.today() + timedelta(days=200)).isoformat()},
    )
    assert goal.status_code == 200 and goal.json()["saved_goal_id"]
    assert len(client.get("/api/plan/goals").json()["goals"]) == 1

    purchase = client.post(
        "/api/plan/purchase",
        json={"item_name": "Headphones", "category": client.get("/api/plan/purchase").json()["context"]["categories"][0], "price": 150, "balance": 2000, "days_left": 10, "urgency": 3},
    )
    assert purchase.status_code == 200, purchase.text
    assert purchase.json()["prediction"]["verdict"] in {"Strong Yes", "Cautious Yes", "Better Wait", "No"}

    brief = client.get("/api/ai/brief").json()
    assert set(brief["runs"]) == {"purchase", "budget", "rules", "goals"} and brief["stale"] == []


def test_admin_routes_need_admin(client, monkeypatch):
    _register(client)
    assert client.get("/api/admin/console").status_code == 403
    client.post("/api/auth/logout")
    monkeypatch.setenv("FINSIGHT_ADMIN_EMAIL", "boss@finsight.test")
    admin = _register(client, "boss@finsight.test")
    assert admin["role"] == "admin"
    console = client.get("/api/admin/console").json()
    assert console["stats"]["user_count"] == 2
    assert client.get("/api/admin/model-evaluation").status_code == 200


def test_settings_round_trip(client):
    _register(client)
    assert client.put("/api/settings/preferences", json={"dashboard_period": "Year to date"}).status_code == 200
    assert client.get("/api/settings").json()["preferences"]["overview_period"] == "Year"
    assert client.get("/api/overview").json()["period"] == "Year"
    assert client.put("/api/settings/preferences", json={"dashboard_period": "Custom"}).status_code == 400
    assert client.post("/api/settings/categories", json={"name": "Pets", "category_type": "expense"}).status_code == 201
    assert "Pets" in client.get("/api/settings").json()["custom_categories"]["expense"]
    assert client.delete("/api/settings/categories/Pets").status_code == 200
    assert client.delete("/api/settings/categories/Pets").status_code == 404


def test_mapped_import_with_whole_number_amounts(client):
    # Whole-number amounts parse as int64; the 0.01 floor for blank or zero amounts must still apply.
    _register(client)
    csv = "Date,Details,Value\n2026-12-01,Salary,1000\n2026-12-02,Grocer,-40\n2026-12-03,Unknown,0\n"
    imported = client.post(
        "/api/transactions/import",
        files={"file": ("bank.csv", csv, "text/csv")},
        data={
            "date_column": "Date",
            "amount_column": "Value",
            "type_column": "(Auto: positive = Income, negative = Expense)",
            "category_column": "(Infer from Description)",
            "description_column": "Details",
        },
    )
    assert imported.status_code == 200, imported.text
    amounts = sorted(r["amount"] for r in client.get("/api/transactions").json()["transactions"])
    assert amounts == [0.01, 40.0, 1000.0]


def test_demo_data_loads_for_two_accounts(client):
    # transaction_id is unique across all accounts, so a second copy of the demo needs fresh ids.
    _register(client, "first@finsight.test")
    first = client.post("/api/settings/demo-data")
    assert first.status_code == 200 and first.json()["ledger_rows"] > 0
    client.post("/api/auth/logout")
    _register(client, "second@finsight.test")
    second = client.post("/api/settings/demo-data")
    assert second.status_code == 200 and second.json()["ledger_rows"] == first.json()["ledger_rows"]
    assert client.post("/api/settings/demo-data").status_code == 200


def test_bearer_token_sign_in(client):
    _register(client)
    client.cookies.clear()
    assert client.post("/api/auth/token", json={"email": "member@finsight.test", "password": "wrong-password"}).status_code == 401
    response = client.post("/api/auth/token", json={"email": "member@finsight.test", "password": PASSWORD})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["token_type"] == "bearer" and body["user"]["email"] == "member@finsight.test"
    assert "set-cookie" not in response.headers
    headers = {"Authorization": f"Bearer {body['token']}"}
    assert client.get("/api/auth/me", headers=headers).status_code == 200
    assert client.get("/api/overview", headers=headers).status_code == 200
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer not-a-valid-token"}).status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": f"Basic {body['token']}"}).status_code == 401
