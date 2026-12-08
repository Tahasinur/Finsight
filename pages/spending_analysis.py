"""Spending Profile: which spending segment you belong to, plus your month-by-month pattern."""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from models.spending_clustering import CLUSTER_FEATURES, fit_spending_clusters
from models.preprocessing import preprocess_transactions
from utils.calculations import transaction_fingerprint
from utils.ui import model_placeholder


PROFILE_COLORS = {
    "Heavy Consumer": "#F87171",
    "Balanced Consumer": "#F59E0B",
    "Light Consumer": "#10B981",
}

_TABLE_FORMATS = {
    "Month": st.column_config.DateColumn(format="MMM YYYY"),
    "Typical purchase amount": st.column_config.NumberColumn(format="$%.2f"),
    "Share of income left over": st.column_config.NumberColumn(format="percent"),
    "Optional spending share": st.column_config.NumberColumn(format="percent"),
    "Day-to-day spending variation": st.column_config.NumberColumn(format="%.0f"),
    "Recent monthly spending pace": st.column_config.NumberColumn(format="$%.0f"),
    "Transactions per month": st.column_config.NumberColumn(format="%.1f"),
}


def render(frame: pd.DataFrame) -> None:
    st.title("Spending Profile")
    st.caption("Which kind of spender your account looks like, and how your months compare with each other.")
    model_placeholder(
        "Spending Profile segments are not connected yet",
        "Segments are learned offline from thousands of real bank accounts and saved as a segment model. "
        "Once it is wired in, your account is assigned to one named segment here. Until then <b>no segment is "
        "shown</b>. The month-by-month pattern below compares your own months with each other only.",
    )
    st.subheader("Your month-by-month pattern")

    if frame.empty:
        st.info("Add transactions across at least three months to discover a spending pattern.")
        return

    signature = transaction_fingerprint(frame)
    try:
        with st.spinner("Analyzing spending behavior..."):
            result = fit_spending_clusters(frame, fingerprint=signature)
    except ValueError as error:
        st.info("There is not enough varied monthly activity to compare spending patterns yet.")
        try:
            monthly = preprocess_transactions(frame).monthly_metrics
        except ValueError as processing_error:
            st.caption(f"Monthly features are unavailable until missing dates or amounts are repaired: {processing_error}")
            return
        if not monthly.empty:
            st.subheader("Available monthly features")
            st.dataframe(monthly, width="stretch", hide_index=True)
        return

    latest = result.assignments.iloc[-1]
    profile_col, position_col, drift_col = st.columns([1.25, 1, 1])
    with profile_col:
        st.markdown("**Latest month looks like**")
        st.markdown(
            f"<div style='font:700 21px Manrope,sans-serif;color:#182721;padding:8px 0;'>"
            f"{result.latest_profile}</div>",
            unsafe_allow_html=True,
        )
        st.caption(f"Latest observed month: {latest['month']:%B %Y} · pattern {result.latest_cluster + 1} of 3")
    position_col.metric("Monthly observations", f"{len(result.assignments):,}")
    drift_col.metric(
        "Pattern shift",
        f"{result.risk_drift:+.2f}" if result.risk_drift is not None else "N/A",
        help="Change in the relative monthly spending-pattern score. Positive means recent months look closer to the heavier-spending pattern; it is not a diagnosis.",
    )
    if len(result.assignments) < 6:
        st.warning("This is an exploratory profile: fewer than six monthly observations are available.")

    points = result.assignments.copy()
    points["month_label"] = points["month"].dt.strftime("%b %Y")
    figure = px.scatter(
        points,
        x="savings_ratio",
        y="discretionary_ratio",
        color="profile",
        text="month_label",
        color_discrete_map=PROFILE_COLORS,
        labels={
            "savings_ratio": "Savings ratio",
            "discretionary_ratio": "Discretionary ratio",
            "profile": "Cluster profile",
        },
    )
    figure.update_traces(textposition="top center", marker=dict(size=12, line=dict(width=1, color="#ffffff")))
    figure.add_trace(
        go.Scatter(
            x=[latest["savings_ratio"]],
            y=[latest["discretionary_ratio"]],
            mode="markers+text",
            name="Latest month",
            text=["You"],
            textposition="bottom right",
            marker=dict(symbol="star", size=19, color="#115E59", line=dict(width=1, color="#ffffff")),
        )
    )
    figure.update_layout(
        template="plotly_white",
        height=410,
        margin=dict(l=16, r=16, t=18, b=18),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="DM Sans, sans-serif", color="#134E4A"),
        legend=dict(font=dict(color="#134E4A")),
        xaxis=dict(tickformat=".0%", gridcolor="#E2E8F0", tickfont=dict(color="#134E4A")),
        yaxis=dict(tickformat=".2%", gridcolor="#E2E8F0", tickfont=dict(color="#134E4A")),
    )
    st.plotly_chart(figure, width="stretch", theme=None, config={"displayModeBar": False})

    st.subheader("What each pattern looks like")
    characteristics = result.cluster_characteristics.rename(
        columns={
            "cluster": "Pattern",
            "profile": "Consumer type",
            "transaction_frequency": "Transactions per month",
            "average_transaction_amount": "Typical purchase amount",
            "savings_ratio": "Share of income left over",
            "discretionary_ratio": "Optional spending share",
            "spending_variance": "Day-to-day spending variation",
            "monthly_burn_rate": "Recent monthly spending pace",
        }
    )
    st.dataframe(characteristics, width="stretch", hide_index=True, column_config=_TABLE_FORMATS)

    st.subheader("Month-by-month details")
    profile_table = result.assignments[
        ["month", "profile", "transaction_frequency", "average_transaction_amount", "savings_ratio", "discretionary_ratio", "spending_variance", "monthly_burn_rate"]
    ].copy().rename(
        columns={
            "month": "Month",
            "profile": "Consumer type",
            "transaction_frequency": "Transactions",
            "average_transaction_amount": "Typical purchase amount",
            "savings_ratio": "Share of income left over",
            "discretionary_ratio": "Optional spending share",
            "spending_variance": "Day-to-day spending variation",
            "monthly_burn_rate": "Recent monthly spending pace",
        }
    )
    st.dataframe(profile_table, width="stretch", hide_index=True, column_config=_TABLE_FORMATS)

    with st.expander("How to read your spending type"):
        st.write("The label compares your monthly transaction count, usual purchase size, amount saved, optional spending, changes in daily costs, and recent spending pace.")
        st.write("Heavy, Balanced, and Light are relative descriptions of this account's recorded history, not personal judgments or financial-risk diagnoses.")
