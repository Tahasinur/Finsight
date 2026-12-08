"""Risk Score: credit-repayment risk from a short card-history form.

The supervised Risk Score model (trained offline on the UCI Default of Credit
Card Clients data) is not wired into the app yet. This page collects the inputs
that model will need, prefilled from the ledger, and shows the engineered
features it will see. It never shows a score until a trained model exists.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from utils.calculations import monthly_cash_flow, transaction_fingerprint
from utils.helpers import format_currency
from utils.ui import model_placeholder, page_header

STATUS_OPTIONS = ["Paid on time", "1 month late", "2 months late", "3+ months late"]
STATUS_DELAY = {option: index for index, option in enumerate(STATUS_OPTIONS)}
MONTHS = 6


def _prefill_history(frame: pd.DataFrame) -> pd.DataFrame:
    """Last six months of spending from the ledger, oldest first.

    Card bills are approximated by monthly expenses and payments assume the bill
    was paid in full; the user edits both.
    """
    months = pd.period_range(end=pd.Timestamp.today().to_period("M"), periods=MONTHS, freq="M")
    expenses = pd.Series(0.0, index=months)
    if not frame.empty:
        cash_flow = monthly_cash_flow(frame, fingerprint=transaction_fingerprint(frame))
        if not cash_flow.empty:
            by_month = cash_flow.set_index(cash_flow["month"].dt.to_period("M"))["expense"]
            expenses = by_month.reindex(months, fill_value=0.0).astype(float)
    return pd.DataFrame(
        {
            "Month": [month.strftime("%b %Y") for month in months],
            "Bill amount": expenses.round(2).to_numpy(),
            "Amount paid": expenses.round(2).to_numpy(),
            "Repayment status": [STATUS_OPTIONS[0]] * MONTHS,
        }
    )


def _engineered_features(limit: float, history: pd.DataFrame) -> dict[str, float]:
    """The same row-wise features the offline model is trained on (see ml/features.py)."""
    bills = history["Bill amount"].astype(float).clip(lower=0)
    paid = history["Amount paid"].astype(float).clip(lower=0)
    delays = history["Repayment status"].map(STATUS_DELAY).fillna(0).astype(int)
    utilisation = bills / limit if limit > 0 else bills * 0
    billed = float(bills.sum())
    steps = pd.Series(range(len(bills)), dtype=float)
    slope = float(steps.cov(bills.reset_index(drop=True)) / steps.var()) if len(bills) > 1 else 0.0
    return {
        "Latest utilisation": float(utilisation.iloc[-1]),
        "Average utilisation": float(utilisation.mean()),
        "Peak utilisation": float(utilisation.max()),
        "Payment ratio": min(float(paid.sum()) / billed, 2.0) if billed > 0 else 1.0,
        "Bill trend (per month, share of limit)": slope / limit if limit > 0 else 0.0,
        "Late months": int((delays > 0).sum()),
        "Longest delay (months)": int(delays.max()),
        "Months paid in full": int((paid >= bills).sum()),
    }


def render(frame: pd.DataFrame) -> None:
    page_header(
        "Risk Score",
        "How likely you are to fall behind on card repayments next month, from your last six months of card history.",
    )
    model_placeholder(
        "The Risk Score model is not connected to the app yet",
        "It is being trained offline on 30,000 real card holders (UCI Default of Credit Card Clients). "
        "Until the trained model is saved to <code>artifacts/</code> and wired in, this page collects your inputs "
        "and shows the features the model will read, but <b>no score is calculated</b>. "
        "Sex and marital status are never used.",
    )

    st.subheader("Your card history")
    st.caption(
        "Bills are prefilled from your monthly expenses and payments assume each bill was paid in full. "
        "Edit any cell to match your card statements."
    )
    with st.form("risk_score_form"):
        limit = st.number_input("Card credit limit ($)", min_value=0.0, value=5000.0, step=500.0, format="%.2f")
        history = st.data_editor(
            _prefill_history(frame),
            hide_index=True,
            width="stretch",
            disabled=["Month"],
            column_config={
                "Bill amount": st.column_config.NumberColumn(min_value=0.0, format="$%.2f"),
                "Amount paid": st.column_config.NumberColumn(min_value=0.0, format="$%.2f"),
                "Repayment status": st.column_config.SelectboxColumn(options=STATUS_OPTIONS, required=True),
            },
            key="risk_history_editor",
        )
        submitted = st.form_submit_button("Prepare my risk check", type="primary")

    if not submitted:
        return
    if limit <= 0:
        st.error("Enter your card credit limit to prepare the check.")
        return

    features = _engineered_features(limit, history)
    st.subheader("What the model will look at")
    cols = st.columns(4)
    cols[0].metric("Latest utilisation", f"{features['Latest utilisation']:.0%}")
    cols[1].metric("Payment ratio", f"{features['Payment ratio']:.2f}")
    cols[2].metric("Late months", features["Late months"])
    cols[3].metric("Months paid in full", features["Months paid in full"])
    table = pd.DataFrame(
        {
            "Feature": list(features.keys()),
            "Value": [f"{value:,.3f}" if isinstance(value, float) else str(value) for value in features.values()],
        }
    )
    st.dataframe(table, hide_index=True, width="stretch")
    st.info(
        f"Inputs are ready: a {format_currency(limit)} limit and {MONTHS} months of history. "
        "A risk score will appear here once the trained model is connected."
    )
