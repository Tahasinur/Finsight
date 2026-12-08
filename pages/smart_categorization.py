"""Smart Categorization: suggest a category from a transaction description.

The text classifier is trained offline (synthetic US bank descriptions, tested
on real MoneyData) and is not wired into the app yet. This page shows how the
ledger is categorized today and marks where suggestions will appear.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from utils.ui import model_placeholder, page_header

UNCATEGORIZED = {"", "other", "uncategorized", "unknown", "misc", "miscellaneous", "nan", "none"}


def _needs_review(category: pd.Series) -> pd.Series:
    return category.fillna("").astype(str).str.strip().str.casefold().isin(UNCATEGORIZED)


def render(frame: pd.DataFrame) -> None:
    page_header(
        "Smart Categorization",
        "Suggests a category for each transaction from its description, so imported bank files need less manual tidying.",
    )
    model_placeholder(
        "Category suggestions are not connected yet",
        "The description classifier is trained offline and checked against a real bank ledger it never saw. "
        "Once its saved model is wired in, each transaction below gets a suggested category with a confidence "
        "you can accept or ignore. Until then <b>no suggestions are shown</b>.",
    )

    with st.form("categorizer_try_form"):
        st.text_input(
            "Try a description",
            placeholder="e.g. TESCO STORES 3297 LONDON",
            help="You can type here now; suggestions start once the model is connected.",
        )
        tried = st.form_submit_button("Suggest a category")
    if tried:
        st.info("No suggestion yet: the categorization model is not connected to the app.")

    if frame.empty or "description" not in frame:
        st.info("Add or import transactions to see how your ledger is categorized.")
        return

    ledger = frame.copy()
    ledger["description"] = ledger["description"].fillna("").astype(str)
    review_mask = _needs_review(ledger["category"])

    cols = st.columns(4)
    cols[0].metric("Transactions", f"{len(ledger):,}")
    cols[1].metric("Distinct descriptions", f"{ledger['description'].str.strip().str.casefold().nunique():,}")
    cols[2].metric("Categories in use", f"{ledger.loc[~review_mask, 'category'].nunique():,}")
    cols[3].metric("Need a category", f"{int(review_mask.sum()):,}")

    st.subheader("How your ledger is categorized today")
    by_category = (
        ledger.loc[~review_mask]
        .groupby(["type", "category"], as_index=False)
        .agg(transactions=("description", "size"), distinct_descriptions=("description", "nunique"))
        .sort_values(["type", "transactions"], ascending=[True, False])
        .rename(
            columns={
                "type": "Type",
                "category": "Category",
                "transactions": "Transactions",
                "distinct_descriptions": "Distinct descriptions",
            }
        )
    )
    st.dataframe(by_category, hide_index=True, width="stretch")

    st.subheader("Transactions waiting for a category")
    if not review_mask.any():
        st.success("Every transaction already has a specific category.")
    else:
        waiting = ledger.loc[review_mask, ["date", "description", "type", "amount", "category"]].sort_values("date", ascending=False)
        waiting = waiting.assign(**{"Suggested category": "Model not connected"})
        st.dataframe(
            waiting.rename(columns=str.capitalize),
            hide_index=True,
            width="stretch",
            column_config={"Date": st.column_config.DateColumn(format="YYYY-MM-DD"), "Amount": st.column_config.NumberColumn(format="$%.2f")},
        )
