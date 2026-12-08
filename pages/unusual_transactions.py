"""Unusual Transactions: flag spending that does not look like you.

The unsupervised anomaly model (Isolation Forest on user-relative features,
scored offline against PersonaLedger labels) is not wired into the app yet.
Meanwhile the page runs one transparent rule that needs no model: a repeat
payment that costs much more than it usually does.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from utils.ui import model_placeholder, page_header

from services.ledger import MIN_PRIOR_PAYMENTS, repeat_cost_spikes  # noqa: E402  (shared with the API)


def render(frame: pd.DataFrame) -> None:
    page_header(
        "Unusual Transactions",
        "Flags payments that look out of character for your account, such as a bill that suddenly costs far more.",
    )
    model_placeholder(
        "The Unusual Transaction Flag model is not connected yet",
        "An Isolation Forest compares each payment with your own history (amount, timing, merchant and category). "
        "It is scored offline against labelled identity-theft data. Once its saved model is wired in, flags from it "
        "will appear here. Until then <b>no model flags are shown</b>; the rule check below is a simple, "
        "transparent stand-in, not the model.",
    )

    if frame.empty:
        st.info("Add or import transactions to check them for unusual payments.")
        return

    st.subheader("Rule check: repeat payments that cost more than usual")
    multiplier = st.slider(
        "Flag a repeat payment when it costs at least this many times its usual amount",
        min_value=1.2,
        max_value=3.0,
        value=1.5,
        step=0.1,
        help=f"Usual amount = median of earlier payments with the same description. Needs at least {MIN_PRIOR_PAYMENTS} earlier payments.",
    )
    spikes = repeat_cost_spikes(frame, multiplier)
    expenses = int((frame["type"] == "expense").sum())
    cols = st.columns(3)
    cols[0].metric("Expenses checked", f"{expenses:,}")
    cols[1].metric("Flagged by the rule", f"{len(spikes):,}")
    cols[2].metric("Extra spent vs usual", f"${float((spikes['amount'] - spikes['usual_amount']).sum()):,.2f}" if not spikes.empty else "$0.00")

    if spikes.empty:
        st.success("No repeat payment costs noticeably more than usual.")
        return
    st.dataframe(
        spikes.rename(
            columns={
                "date": "Date",
                "description": "Description",
                "category": "Category",
                "amount": "Amount",
                "usual_amount": "Usual amount",
                "times_usual": "Times usual",
            }
        ),
        hide_index=True,
        width="stretch",
        column_config={
            "Date": st.column_config.DateColumn(format="YYYY-MM-DD"),
            "Amount": st.column_config.NumberColumn(format="$%.2f"),
            "Usual amount": st.column_config.NumberColumn(format="$%.2f"),
            "Times usual": st.column_config.NumberColumn(format="%.1fx"),
        },
    )
