"""The trained-model features: training functions on small made-up data, then the API that uses them."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api.config import Settings
from api.main import create_app
from ml.anomaly import anomaly_scores, payment_features, train_anomaly
from ml.categorizer import model_text, train_categorizer
from ml.data import BILL_COLUMNS, CLEAN_COLUMNS, PAY_STATUS_COLUMNS, PAYMENT_COLUMNS
from ml.risk import RISK_FEATURES, best_threshold, friedman_nemenyi, risk_frame, train_risk
from services import advisors, ml_models

PASSWORD = "correct-horse-battery"
HISTORY = [{"month": f"M{i}", "bill": 500, "paid": 500, "status": "Paid on time"} for i in range(6)]
CARD = {"credit_limit": 2000, "age": 30, "education": "University", "history": HISTORY}


def _people(n: int = 600) -> pd.DataFrame:
    rng = np.random.default_rng(0)
    late = rng.integers(0, 2, n)
    frame = pd.DataFrame({"client_id": np.arange(1, n + 1), "LIMIT_BAL": rng.integers(10, 500, n) * 1000, "SEX": 1, "EDUCATION": rng.integers(1, 5, n), "MARRIAGE": 1, "AGE": rng.integers(21, 70, n)})
    for column in PAY_STATUS_COLUMNS:
        frame[column] = np.where(late == 1, rng.integers(0, 3, n), -1)
    for column in BILL_COLUMNS:
        frame[column] = (frame["LIMIT_BAL"] * rng.random(n)).astype(int)
    for column in PAYMENT_COLUMNS:
        frame[column] = (frame["LIMIT_BAL"] * rng.random(n) * 0.3).astype(int)
    frame["default"] = (rng.random(n) < np.where(late == 1, 0.6, 0.1)).astype(int)
    return frame[CLEAN_COLUMNS]


def test_risk_features_do_not_depend_on_currency():
    people = _people(20)
    scaled = people.copy()
    money = ["LIMIT_BAL", *BILL_COLUMNS, *PAYMENT_COLUMNS]
    scaled[money] = scaled[money] * 7
    pd.testing.assert_frame_equal(risk_frame(people), risk_frame(scaled))
    assert list(risk_frame(people).columns) == RISK_FEATURES
    assert not {"SEX", "MARRIAGE", "default"} & set(RISK_FEATURES)


def test_threshold_moves_down_when_misses_cost_more():
    y = np.array([0] * 80 + [1] * 20)
    probability = np.concatenate([np.linspace(0.0, 0.6, 80), np.linspace(0.2, 0.9, 20)])
    threshold, curve = best_threshold(y, probability)
    assert threshold < 0.5 and min(point["cost"] for point in curve) == pytest.approx(next(p["cost"] for p in curve if p["threshold"] == threshold))


def test_friedman_ranks_the_better_model_first():
    rng = np.random.default_rng(1)
    result = friedman_nemenyi({name: mean + rng.normal(0, 0.001, 15) for name, mean in [("weak", 0.6), ("strong", 0.8), ("middle", 0.7)]})
    assert result["best"] == "strong" and result["p_value"] < 0.001
    assert result["ranks"][-1]["differs_from_best"]


@pytest.fixture(scope="module")
def artifacts(tmp_path_factory):
    """Quick real training runs on small made-up data."""
    out = tmp_path_factory.mktemp("artifacts")
    silent = lambda *_: None
    train_risk(_people(), out / "risk", quick=True, log=silent)

    merchants = {"Food": ["tesco", "aldi", "lidl", "kfc", "subway", "costa", "greggs", "asda"], "Transportation": ["uber", "shell", "trainline", "bp", "lyft", "metro", "parking", "esso"]}
    synthetic = pd.DataFrame([{"text": model_text(f"{name} store {i}", "expense"), "category": category} for category, names in merchants.items() for name in names for i in range(12)])
    train_categorizer(synthetic, None, out / "categorizer", quick=True, log=silent)

    rng = np.random.default_rng(2)
    payments = pd.DataFrame(
        [
            {"user_id": user, "timestamp": pd.Timestamp("2026-01-01") + pd.Timedelta(days=int(i)), "merchant_name": f"shop{i % 3}", "merchant_type": "grocery", "card_present": 1.0, "amount": float(rng.normal(20, 2)) if i % 20 else 900.0, "is_unusual": i % 20 == 0}
            for user in range(20)
            for i in range(40)
        ]
    )
    train_anomaly(payments, out / "anomaly", quick=True, log=silent)
    return out


def test_isolation_forest_scores_the_odd_payment_highest():
    amounts = pd.Series([20.0, 21, 19, 22, 20] * 8 + [900.0])
    features = payment_features(pd.Series(pd.date_range("2026-01-01", periods=41)), amounts, pd.Series(["shop"] * 40 + ["unknown"]), pd.Series(["Food"] * 41))
    scores = anomaly_scores(features, {"n_estimators": 100, "max_samples": 64})
    assert int(np.argmax(scores)) == 40


def test_card_row_puts_the_latest_month_first():
    history = [dict(HISTORY[0]) for _ in range(6)]
    history[-1].update(bill=900, paid=100, status="2 months late")
    row = ml_models.card_row(1000, 25, "High school", history).iloc[0]
    assert (row["BILL_AMT1"], row["PAY_1"], row["PAY_2"], row["EDUCATION"]) == (900, 2, -1, 3)


def test_purchase_verdicts():
    def verdict(price, balance=5000, income=3000, expenses=1000, risk=None):
        return advisors.verdict_from(advisors.affordability_checks(price, balance, income, expenses, risk))

    assert verdict(100) == "Strong Yes"
    assert verdict(1500) == "Cautious Yes"
    assert verdict(4500) == "Better Wait"
    assert verdict(6000) == "No"
    risky = {"probability": 0.8, "base_rate": 0.22, "band": "High", "flagged": True}
    assert verdict(100, risk=risky) == "Better Wait"


def _client(tmp_path, artifacts_dir):
    settings = Settings(db_path=tmp_path / "db.sqlite3", secret_key="test", artifacts_dir=artifacts_dir)
    return TestClient(create_app(settings))


def _register(client, email="a@finsight.test"):
    assert client.post("/api/auth/register", json={"email": email, "display_name": "A", "password": PASSWORD}).status_code == 201


def test_risk_score_flows_into_the_purchase_check(tmp_path, artifacts):
    with _client(tmp_path, artifacts) as client:
        _register(client)
        form = client.get("/api/insights/risk").json()
        assert form["model_connected"] and form["latest"] is None
        scored = client.post("/api/insights/risk/score", json=CARD)
        assert scored.status_code == 200, scored.text
        assert 0 <= scored.json()["probability"] <= 1 and len(scored.json()["reasons"]) == 5
        again = client.get("/api/insights/risk").json()
        assert again["latest"]["probability"] == pytest.approx(scored.json()["probability"]) and again["credit_limit"] == 2000

        bought = client.post("/api/plan/purchase", json={"item_name": "Desk", "category": "Education", "price": 50, "balance": 1000, "days_left": 5, "urgency": 3}).json()
        assert bought["risk"]["probability"] == pytest.approx(scored.json()["probability"])
        assert [c["check"] for c in bought["checks"]][-1] == "Repayment risk"

        assert client.post("/api/insights/risk/score", json={**CARD, "age": 12}).status_code == 422
        assert client.post("/api/insights/risk/score", json={**CARD, "history": HISTORY[:3]}).status_code == 422
        assert client.post("/api/insights/risk/score", json={**CARD, "education": "x"}).status_code == 400


def test_categories_and_unusual_flags_use_the_saved_models(tmp_path, artifacts):
    with _client(tmp_path, artifacts) as client:
        _register(client)
        suggestion = client.post("/api/insights/categorization/suggest", json={"description": "UBER TRIP"}).json()
        assert suggestion["model_connected"] and suggestion["suggestion"] == "Transportation"

        start = date.today() - timedelta(days=60)
        rows = ["date,type,category,amount,description"] + [f"{start + timedelta(days=i)},expense,Food,{20 + i % 3},shop{i % 3}" for i in range(30)]
        rows.append(f"{date.today()},expense,Food,2500,strange vendor")
        assert client.post("/api/transactions/import", files={"file": ("a.csv", "\n".join(rows), "text/csv")}).status_code == 200
        flags = client.get("/api/insights/unusual").json()["model"]
        assert flags["ready"] and flags["flags"][0]["description"] == "strange vendor"

        bank = "Date,Details,Value\n2026-01-05,UBER TRIP HELP,-12\n"
        imported = client.post(
            "/api/transactions/import",
            files={"file": ("b.csv", bank, "text/csv")},
            data={"date_column": "Date", "amount_column": "Value", "type_column": "(Auto: positive = Income, negative = Expense)", "category_column": "(Infer from Description)", "description_column": "Details"},
        ).json()
        assert imported == {"imported": 1, "categorised_by_model": 1}


def test_model_lab_is_admin_only(tmp_path, artifacts, monkeypatch):
    monkeypatch.setenv("FINSIGHT_ADMIN_EMAIL", "boss@finsight.test")
    with _client(tmp_path, artifacts) as client:
        _register(client)
        assert client.get("/api/admin/model-lab").status_code == 403
        client.post("/api/auth/logout")
        _register(client, "boss@finsight.test")
        lab = client.get("/api/admin/model-lab").json()
        assert lab["risk"]["quick"] and lab["categorizer"]["real_test"] is None and lab["anomaly"]["evaluation"]
        assert lab["clustering"] is None
        shap = lab["risk"]["shap"]
        assert set(shap) == set(lab["risk"]["permutation"]) and all(len(rows) > 3 for rows in shap.values())


def test_sessions_are_revoked_server_side(tmp_path):
    app_client = _client(tmp_path, tmp_path / "none")
    with app_client as first:
        _register(first)
        stolen = first.cookies.get("finsight_session")
        second = TestClient(first.app)
        assert second.post("/api/auth/login", json={"email": "a@finsight.test", "password": PASSWORD}).status_code == 200

        # Changing the password signs out every other device but not this one.
        assert first.post("/api/profile/password", json={"current_password": PASSWORD, "new_password": PASSWORD + "!"}).status_code == 204
        assert first.get("/api/auth/me").status_code == 200
        assert second.get("/api/auth/me").status_code == 401

        # A copied cookie stops working after sign-out.
        assert first.post("/api/auth/logout").status_code == 204
        replay = TestClient(first.app)
        replay.cookies.set("finsight_session", stolen)
        assert replay.get("/api/auth/me").status_code == 401


def test_clearing_data_never_opens_the_default_database(tmp_path, monkeypatch):
    import sqlite3

    from utils.paths import AUTH_DB_PATH

    opened = []
    connect = sqlite3.connect
    monkeypatch.setattr(sqlite3, "connect", lambda path, *a, **k: (opened.append(str(path)), connect(path, *a, **k))[1])
    with _client(tmp_path, tmp_path / "none") as client:
        _register(client)
        assert client.post("/api/settings/demo-data").status_code == 200
        assert client.delete("/api/settings/data").status_code == 204
        assert client.get("/api/transactions").json()["transactions"] == []
    assert opened and str(AUTH_DB_PATH) not in opened


def test_figures_are_admin_only_and_cannot_escape_their_folder(tmp_path, artifacts, monkeypatch):
    monkeypatch.setenv("FINSIGHT_ADMIN_EMAIL", "boss@finsight.test")
    with _client(tmp_path, artifacts) as client:
        _register(client)
        assert client.get("/api/admin/figures/risk/roc.png").status_code == 403
        client.post("/api/auth/logout")
        _register(client, "boss@finsight.test")
        ok = client.get("/api/admin/figures/risk/roc.png")
        assert ok.status_code == 200 and ok.headers["content-type"] == "image/png"
        for bad in ["/api/admin/figures/risk/..%2Fmodel.joblib", "/api/admin/figures/risk/model.joblib", "/api/admin/figures/other/roc.png", "/api/admin/figures/risk/nope.png"]:
            assert client.get(bad).status_code == 404, bad


def test_categoriser_learns_from_a_real_ledger_and_reports_on_unseen_merchants(tmp_path):
    names = {"Food": ["tesco", "aldi", "lidl", "kfc", "subway", "costa", "greggs", "asda", "spar", "coop"], "Transportation": ["uber", "shell", "trainline", "bp", "lyft", "metro", "parking", "esso", "arriva", "tfl"]}
    frame = pd.DataFrame([{"text": model_text(f"{n} store {i}", "expense"), "category": c} for c, ns in names.items() for n in ns for i in range(10)])
    real = pd.DataFrame([{"text": model_text(f"{n} gb london", "expense"), "category": c} for c, ns in names.items() for n in ns for _ in range(4)])
    metrics = train_categorizer(frame, real, tmp_path, quick=True, log=lambda *_: None)
    assert metrics["real_test"]["rows"] + metrics["real_train_rows"] == len(real)
    assert metrics["real_baseline"] is not None and metrics["real_weight"] in (0, 1, 3)


def test_a_persons_own_history_beats_the_model():
    ledger = pd.DataFrame(
        {
            "date": pd.to_datetime(["2026-01-01"] * 4),
            "type": ["expense"] * 4,
            "category": ["Entertainment"] * 3 + ["Food"],
            "amount": [5.0] * 4,
            "description": ["Corner Cafe 12", "Corner Cafe 77", "corner cafe", "Other Place"],
        }
    )
    got = ml_models.suggest_with_history(Path("nowhere"), ledger, ["CORNER CAFE 9", "Other Place"], ["expense", "expense"])
    assert got[0][2] == "your history" and got[0][0] == "Entertainment"
    assert got[1][2] == "none"  # seen once only, and no model trained here


def test_spending_clusters_work_when_there_is_no_income():
    from models.spending_clustering import fit_spending_clusters

    rows = [{"transaction_id": f"{m}-{i}", "date": pd.Timestamp(2026, m, i + 1), "type": "expense", "category": "Food", "amount": float(m * 10 + i * m), "description": f"shop{i}"} for m in range(1, 7) for i in range(m + 2)]
    result = fit_spending_clusters(pd.DataFrame(rows))
    assert len(result.assignments) == 6 and result.latest_profile


def test_the_app_page_is_never_served_stale(tmp_path):
    from api.config import FRONTEND_DIST

    if not (FRONTEND_DIST / "index.html").is_file():
        pytest.skip("frontend not built")
    with _client(tmp_path, tmp_path / "none") as client:
        for path in ["/", "/overview", "/transactions"]:
            assert client.get(path).headers["cache-control"] == "no-cache", path


def test_history_lists_saved_results_and_a_large_ledger_is_complete(tmp_path):
    with _client(tmp_path, tmp_path / "none") as client:
        _register(client)
        assert client.get("/api/history").json() == {"entries": []}
        assert client.post("/api/plan/rules", json={"reserve_current": 0, "reserve_target": 100, "debt_payment": 0}).status_code == 200
        assert client.post("/api/plan/budget", json={"monthly_income": 1000, "targets": {"housing": 300}}).status_code == 200
        entries = client.get("/api/history").json()["entries"]
        assert [e["type"] for e in entries] == ["budget", "rules"] and all(e["title"] and e["detail"] for e in entries)

        csv = "date,type,category,amount,description\n" + "".join(f"2026-03-{i % 28 + 1:02d},expense,Food,{i + 1},shop\n" for i in range(300))
        assert client.post("/api/transactions/import", files={"file": ("a.csv", csv, "text/csv")}).status_code == 200
        listed = client.get("/api/transactions").json()["transactions"]
        assert len(listed) == 300 and listed[0]["date"] >= listed[-1]["date"] and isinstance(listed[0]["amount"], float)


def test_reports_download_as_pdf_and_stay_private(tmp_path):
    with _client(tmp_path, tmp_path / "none") as client:
        _register(client)
        assert client.get("/api/reports/latest/rules.pdf").status_code == 404
        assert client.get("/api/reports/summary.pdf").content.startswith(b"%PDF-")
        assert client.post("/api/settings/demo-data").status_code == 200
        assert client.post("/api/plan/rules", json={"reserve_current": 0, "reserve_target": 100, "debt_payment": 0}).status_code == 200
        assert client.post("/api/plan/budget", json={"monthly_income": 1000, "targets": {"housing": 300}}).status_code == 200
        assert client.post("/api/plan/goals", json={"goal_name": "Bike $", "target_amount": 500, "current_savings": 0, "max_monthly_saving": 200, "deadline": (date.today() + timedelta(days=200)).isoformat()}).status_code == 200
        assert client.post("/api/plan/purchase", json={"item_name": "Desk", "category": "Education", "price": 50, "balance": 1000, "days_left": 5, "urgency": 3}).status_code == 200
        for kind in ["rules", "budget", "goals", "purchase"]:
            response = client.get(f"/api/reports/latest/{kind}.pdf")
            assert response.status_code == 200 and response.content.startswith(b"%PDF-"), kind
            assert response.headers["content-type"] == "application/pdf" and f"finsight_{kind}_" in response.headers["content-disposition"]
        run_id = client.get("/api/history").json()["entries"][0]["id"]
        assert client.get(f"/api/reports/run/{run_id}.pdf").status_code == 200
        assert client.get("/api/reports/summary.pdf").status_code == 200

        client.post("/api/auth/logout")
        assert client.get(f"/api/reports/run/{run_id}.pdf").status_code == 401
        _register(client, "other@finsight.test")
        assert client.get(f"/api/reports/run/{run_id}.pdf").status_code == 404
