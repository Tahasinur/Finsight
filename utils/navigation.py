"""In-app page navigation for the FinSight AI workspace.

The app runs as a single Streamlit page; the active workspace page is a slug kept
in ``st.session_state[PAGE_KEY]``. Pages switch pages through ``go_to`` (usually as
a button ``on_click`` callback) instead of HTML links, because a plain link
reloads the browser tab and starts a new Streamlit session. Deep links still work
through the ``?nav=<slug>`` query parameter, which ``app.py`` consumes on load.
"""

from __future__ import annotations

import streamlit as st

PAGE_KEY = "finsight_page"
DEFAULT_PAGE = "overview"

# Older slugs and page names that still arrive through ?nav= links or saved state.
PAGE_ALIASES = {
    "dashboard": "overview",
    "spending-insights": "spending",
    "spending-profile": "spending",
    "goal": "goals",
    "summary": "ai",
    "model-lab": "model-evaluation",
    "data-processing": "data",
    "clean": "data",
}


def resolve_slug(slug: str | None) -> str | None:
    if not slug:
        return None
    slug = str(slug).strip().lower()
    return PAGE_ALIASES.get(slug, slug)


def current_page() -> str:
    return st.session_state.get(PAGE_KEY, DEFAULT_PAGE)


def go_to(slug: str) -> None:
    """Switch the workspace page. Safe to use as a widget callback."""
    st.session_state[PAGE_KEY] = resolve_slug(slug) or DEFAULT_PAGE


def nav_link(label: str, slug: str, *, key: str, icon: str | None = None) -> None:
    """A small text-style button that opens another workspace page."""
    st.button(label, key=key, icon=icon, type="tertiary", on_click=go_to, args=(slug,))
