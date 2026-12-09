"""Overview, Clean My Data and the Insights pages.

Spending Profile segments, Risk Score, Smart Categorization and the anomaly model are not
connected yet; these endpoints say so with ``model_connected: false`` and never invent output.
"""

from __future__ import annotations

from datetime import date

import pandas as pd
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from api.deps import Session, current_session
from models.preprocessing import preprocess_transactions
from models.spending_clustering import fit_spending_clusters
from services.ledger import (
    PERIOD_FROM_PREFERENCE,
    PERIODS,
    STATUS_OPTIONS,
    categorization_summary,
    default_period,
    overview,
    repeat_cost_spikes,
    repeat_payment_count,
    risk_features,
    risk_prefill,
)
from services.serialize import to_jsonable
from utils.auth import get_user_goals, get_user_preferences
from utils.calculations import monthly_cash_flow, transaction_fingerprint

router = APIRouter(tags=["insights"])
TABLE_ROW_LIMIT = 200


@router.get("/overview")
def get_overview(period: str | None = Query(None), session: Session = Depends(current_session)) -> dict:
    preferences = get_user_preferences(session.user_id, session.db_path)
    frame = session.ledger()
    today = date.today()
    goals = get_user_goals(session.user_id, session.db_path, active_only=True)
    initial_balance = float(preferences["initial_balance"] or 0.0)
    if period in PERIODS:
        # The user picked this period: show it even when it is empty.
        return to_jsonable(overview(frame, period, today, initial_balance, goals))
    preferred = PERIOD_FROM_PREFERENCE.get(preferences["dashboard_period"], "Month")
    chosen = default_period(frame, preferred, today)
    return to_jsonable(overview(frame, chosen, today, initial_balance, goals, fallback_from=preferred))


def _table(frame: pd.DataFrame) -> dict:
    shown = frame.drop(columns=["transaction_id"], errors="ignore")
    return {"total": int(len(shown)), "columns": [str(c) for c in shown.columns], "rows": to_jsonable(shown.head(TABLE_ROW_LIMIT))}


@router.get("/data/cleaning")
def data_cleaning(session: Session = Depends(current_session)) -> dict:
    frame = session.ledger()
    try:
        result = preprocess_transactions(frame)
    except ValueError as error:
        return {"ok": False, "error": str(error)}
    latest = result.monthly_metrics.iloc[-1] if not result.monthly_metrics.empty else None
    return {
        "ok": True,
        "ledger_rows": int(len(frame)),
        "missing_values": int(result.missing_values.sum()),
        "missing_by_column": to_jsonable(result.missing_values),
        "encoded_count": int(result.encoded_features.shape[1]),
        "normalized_count": int(result.normalized_features.shape[1]),
        "feature_count": int(result.model_features.shape[1]),
        "raw": _table(result.raw_data),
        "cleaned": _table(result.cleaned_data),
        "encoded": _table(result.encoded_features),
        "normalized": _table(result.normalized_features),
        "monthly": _table(result.monthly_metrics),
        "model_features": _table(result.model_features),
        "latest": to_jsonable(
            None
            if latest is None
            else {
                "month": latest["month"],
                "savings_ratio": latest["savings_ratio"],
                "monthly_burn_rate": latest["monthly_burn_rate"],
                "discretionary_ratio": latest["discretionary_ratio"],
            }
        ),
    }


@router.get("/insights/spending")
def spending_profile(session: Session = Depends(current_session)) -> dict:
    frame = session.ledger()
    base = {"model_connected": False, "segment": None}
    if frame.empty:
        return {**base, "status": "empty"}
    try:
        result = fit_spending_clusters(frame, fingerprint=transaction_fingerprint(frame))
    except ValueError as error:
        try:
            monthly = preprocess_transactions(frame).monthly_metrics
        except ValueError as processing_error:
            return {**base, "status": "insufficient", "message": str(error), "monthly": [], "monthly_error": str(processing_error)}
        return {**base, "status": "insufficient", "message": str(error), "monthly": to_jsonable(monthly)}
    latest = result.assignments.iloc[-1]
    columns = ["month", "profile", "cluster", "transaction_frequency", "average_transaction_amount", "savings_ratio", "discretionary_ratio", "spending_variance", "monthly_burn_rate"]
    return {
        **base,
        "status": "ok",
        "latest_profile": result.latest_profile,
        "latest_cluster": int(result.latest_cluster),
        "latest_month": to_jsonable(latest["month"]),
        "observations": int(len(result.assignments)),
        "pattern_shift": to_jsonable(result.risk_drift),
        "months": to_jsonable(result.assignments[[c for c in columns if c in result.assignments]]),
        "patterns": to_jsonable(result.cluster_characteristics),
    }


@router.get("/insights/risk")
def risk_form(session: Session = Depends(current_session)) -> dict:
    frame = session.ledger()
    expenses = pd.Series(dtype=float)
    if not frame.empty:
        cash_flow = monthly_cash_flow(frame, fingerprint=transaction_fingerprint(frame))
        if not cash_flow.empty:
            expenses = cash_flow.set_index(cash_flow["month"].dt.to_period("M"))["expense"]
    return {"model_connected": False, "status_options": STATUS_OPTIONS, "history": risk_prefill(expenses, date.today())}


class RiskMonth(BaseModel):
    month: str
    bill: float = Field(ge=0)
    paid: float = Field(ge=0)
    status: str


class RiskBody(BaseModel):
    credit_limit: float = Field(gt=0)
    history: list[RiskMonth] = Field(min_length=1, max_length=12)


@router.post("/insights/risk/features")
def risk_inputs(body: RiskBody, session: Session = Depends(current_session)) -> dict:
    features = risk_features(
        body.credit_limit,
        [m.bill for m in body.history],
        [m.paid for m in body.history],
        [m.status for m in body.history],
    )
    return {"model_connected": False, "score": None, "features": features}


@router.get("/insights/unusual")
def unusual(multiplier: float = Query(1.5, ge=1.1, le=5.0), session: Session = Depends(current_session)) -> dict:
    frame = session.ledger()
    flagged = repeat_cost_spikes(frame, multiplier) if not frame.empty else pd.DataFrame()
    return {
        "model_connected": False,
        "multiplier": multiplier,
        "expense_count": int((frame["type"] == "expense").sum()) if not frame.empty else 0,
        "repeat_descriptions": repeat_payment_count(frame) if not frame.empty else 0,
        "flagged": to_jsonable(flagged),
    }


@router.get("/insights/categorization")
def categorization(session: Session = Depends(current_session)) -> dict:
    return {"model_connected": False, **to_jsonable(categorization_summary(session.ledger()))}


class SuggestBody(BaseModel):
    description: str = Field(min_length=1, max_length=200)


@router.post("/insights/categorization/suggest")
def suggest_category(body: SuggestBody, session: Session = Depends(current_session)) -> dict:
    return {"model_connected": False, "suggestion": None, "message": "No suggestion yet: the categorization model is not connected to the app."}
