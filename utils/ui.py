"""Shared Streamlit presentation pieces for FinSight AI pages."""

from __future__ import annotations

import html

import streamlit as st


def page_header(title: str, caption: str | None = None) -> None:
    st.title(title)
    if caption:
        st.caption(caption)


def model_placeholder(title: str, body: str, *, status: str = "Model not connected yet") -> None:
    """A clearly marked card for features whose trained model is not wired in.

    Pages use this instead of showing made-up predictions: the card says what
    the feature will do and what is still missing.
    """
    st.markdown(
        f"""<div class="fs-placeholder-card">
        <div class="fs-placeholder-badge">{html.escape(status)}</div>
        <div class="fs-placeholder-title">{html.escape(title)}</div>
        <div class="fs-placeholder-body">{body}</div>
        </div>""",
        unsafe_allow_html=True,
    )
