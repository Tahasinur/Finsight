"""Overview: the transaction-backed money snapshot for the selected period."""

from __future__ import annotations

from datetime import date, timedelta
import html
from pathlib import Path
import re
import textwrap

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from utils.auth import get_user_goals, get_user_preferences
from utils.navigation import go_to, nav_link

# Saved "Overview default period" preference -> period switcher option.
PERIOD_FROM_PREFERENCE = {"This month": "Month", "Last 30 days": "30 days", "Year to date": "Year", "Custom": "Month"}
INCOME_COLOR = "#0D5C4E"
SPEND_COLOR = "#F87171"
CATEGORY_COLORS = ["#0D5C4E", "#2DD4BF", "#F59E0B", "#7C3AED", "#CBD5E1"]
AVATAR_STYLES = [
    ("#E6F7F2", "#0D5C4E"),
    ("#EDE9FE", "#7C3AED"),
    ("#FEF3C7", "#D97706"),
    ("#FEE2E2", "#EF4444"),
    ("#E0F2FE", "#0369A1"),
]


def _clean_html(html_str: str) -> str:
    """Strip indentation and HTML comments so Markdown does not treat HTML as a code block."""
    cleaned = re.sub(r"<!--.*?-->", "", html_str, flags=re.DOTALL)
    return "\n".join(line.strip() for line in cleaned.splitlines() if line.strip())


def _period_bounds(period: str, today: date) -> tuple[date, date, date, date]:
    """Current window (start, end) and the previous window of the same length."""
    if period == "30 days":
        start = today - timedelta(days=29)
        prev_end = start - timedelta(days=1)
        prev_start = prev_end - timedelta(days=29)
    elif period == "Year":
        start = date(today.year, 1, 1)
        prev_start = date(today.year - 1, 1, 1)
        try:
            prev_end = today.replace(year=today.year - 1)
        except ValueError:  # 29 February
            prev_end = date(today.year - 1, 2, 28)
    else:
        start = today.replace(day=1)
        prev_month_end = start - timedelta(days=1)
        prev_start = prev_month_end.replace(day=1)
        prev_end = min(prev_start + (today - start), prev_month_end)
    return start, today, prev_start, prev_end


def _window(frame: pd.DataFrame, start: date, end: date) -> pd.DataFrame:
    if frame.empty or "date" not in frame:
        return frame.iloc[0:0]
    days = frame["date"].dt.date
    return frame.loc[(days >= start) & (days <= end)]


def _totals(frame: pd.DataFrame) -> tuple[float, float]:
    if frame.empty:
        return 0.0, 0.0
    income = float(frame.loc[frame["type"] == "income", "amount"].sum())
    expenses = float(frame.loc[frame["type"] == "expense", "amount"].sum())
    return income, expenses


def _arrow(up: bool, color: str) -> str:
    points = "18 15 12 9 6 15" if up else "6 9 12 15 18 9"
    return (
        f'<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="3" '
        f'stroke-linecap="round" stroke-linejoin="round"><polyline points="{points}"></polyline></svg>'
    )


def _change_line(current: float, previous: float, *, good_when_up: bool, label: str, hero: bool = False) -> str:
    """Trend line comparing the period with the previous window of the same length."""
    css_neutral = "fw-hero-trend" if hero else "fw-trend-muted"
    if previous <= 0:
        text = f"Nothing recorded in the previous {label}" if current > 0 else f"No activity in this or the previous {label}"
        return f'<div class="{css_neutral}"><span>{text}</span></div>'
    change = (current - previous) / previous
    up = change >= 0
    if hero:
        css, color = "fw-hero-trend", "#6EE7B7"
    elif up == good_when_up:
        css, color = "fw-trend-green", "#0D5C4E"
    else:
        css, color = "fw-trend-coral", "#EF4444"
    return f'<div class="{css}">{_arrow(up, color)}<span>{abs(change):.1%} vs previous {label}</span></div>'


def _relative_day(day: date, today: date) -> str:
    if day == today:
        return "Today"
    if day == today - timedelta(days=1):
        return "Yesterday"
    return day.strftime("%d %b %Y") if day.year != today.year else day.strftime("%d %b")


def _section_header(title: str, subtitle: str, link_label: str | None = None, link_slug: str | None = None, key: str = "") -> None:
    left, right = st.columns([3, 1.2], vertical_alignment="center")
    left.markdown(
        _clean_html(
            f"""
            <div class="fw-section-title-wrap">
              <h3 class="fw-section-title">{html.escape(title)}</h3>
              <span class="fw-section-subtitle">{html.escape(subtitle)}</span>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )
    if link_label and link_slug:
        with right:
            nav_link(link_label, link_slug, key=f"dash_link_{key}", icon=":material/chevron_right:")


def render(frame: pd.DataFrame, store_path: str | Path | None = None) -> None:
    user_id = st.session_state.get("user_id")

    # 1. Period selection: session state, seeded from ?period= when present.
    switcher_key = f"dash_period_switcher_{user_id or 'guest'}"
    user_prefs = get_user_preferences(user_id) if user_id else {}
    if switcher_key not in st.session_state:
        st.session_state[switcher_key] = PERIOD_FROM_PREFERENCE.get(user_prefs.get("dashboard_period"), "Month")
    query_period = st.query_params.get("period")
    if query_period in ("Month", "30days", "Year"):
        st.session_state[switcher_key] = {"Month": "Month", "30days": "30 days", "Year": "Year"}[query_period]
        del st.query_params["period"]
    current_period = st.session_state.get(switcher_key) or "Month"

    today = date.today()
    if current_period == "30 days":
        date_eyebrow = f"LAST 30 DAYS · {today.strftime('%d %B %Y').upper()}"
        period_subtitle = "Here's what's happening with your money over the last 30 days."
        period_word = "30 days"
    elif current_period == "Year":
        date_eyebrow = f"YEAR TO DATE · {today.year}"
        period_subtitle = f"Here's what's happening with your money in {today.year}."
        period_word = "year to date"
    else:
        date_eyebrow = today.strftime("%A, %d %B").upper()
        period_subtitle = "Here's what's happening with your money this month."
        period_word = "month to date"

    # 2. Metrics from the ledger.
    initial_balance = float(user_prefs.get("initial_balance", 0.0) or 0.0)
    start, end, prev_start, prev_end = _period_bounds(current_period, today)
    period_frame = _window(frame, start, end)
    previous_frame = _window(frame, prev_start, prev_end)
    income, expenses = _totals(period_frame)
    prev_income, prev_expenses = _totals(previous_frame)
    net_flow = income - expenses
    lifetime_income, lifetime_expenses = _totals(frame)
    balance = initial_balance + lifetime_income - lifetime_expenses
    savings_rate = (net_flow / income * 100) if income > 0 else None
    prev_savings_rate = ((prev_income - prev_expenses) / prev_income * 100) if prev_income > 0 else None

    # 3. Scoped CSS for the Overview.
    st.markdown(
        textwrap.dedent(
            """\
            <style>
            @import url('https://fonts.googleapis.com/css2?family=DM+Sans:ital,opsz,wght@0,9..40,400..700;1,9..40,400..700&family=Manrope:wght@500;600;700;800&display=swap');

            /* Hide Streamlit default chrome */
            #MainMenu, footer {
                display: none !important;
            }

            /* Page background and main container */
            .stApp {
                background-color: #F8FAFC !important;
            }
            .stApp [data-testid="stAppViewContainer"] {
                background-color: #F8FAFC !important;
            }
            .stApp .block-container,
            .stApp [data-testid="stMain"] .block-container {
                max-width: 960px !important;
                padding-top: 36px !important;
                padding-bottom: 64px !important;
                padding-left: 28px !important;
                padding-right: 28px !important;
                margin: 0 auto !important;
            }

            /* Top Bar Header */
            .fw-dash-topbar {
                display: flex;
                justify-content: space-between;
                align-items: flex-start;
                margin-bottom: 24px;
            }
            .fw-date-eyebrow {
                font-family: 'DM Sans', sans-serif;
                font-size: 11px;
                font-weight: 800;
                letter-spacing: 1.4px;
                color: #0D5C4E;
                text-transform: uppercase;
                margin-bottom: 8px;
            }
            .fw-dash-title {
                font-family: 'Manrope', sans-serif !important;
                font-weight: 800 !important;
                font-size: 38px !important;
                letter-spacing: -0.9px !important;
                color: #0F172A !important;
                line-height: 1.15 !important;
                margin: 0 0 6px 0 !important;
            }
            .fw-dash-subtitle {
                font-family: 'DM Sans', sans-serif !important;
                font-size: 14px !important;
                color: #64748B !important;
                margin: 0 !important;
            }

            /* Top Actions */
            .fw-top-actions-row {
                display: flex;
                align-items: center;
                justify-content: flex-end;
                gap: 12px;
            }
            .fw-bell-btn {
                width: 40px;
                height: 40px;
                background: #FFFFFF;
                border: 1px solid #E2E8F0;
                border-radius: 12px;
                display: flex;
                align-items: center;
                justify-content: center;
                position: relative;
                box-shadow: 0 1px 3px rgba(0,0,0,0.02);
                cursor: pointer;
            }
            .fw-bell-dot {
                position: absolute;
                top: 8px;
                right: 8px;
                width: 7px;
                height: 7px;
                background: #EF4444;
                border-radius: 50%;
                border: 1.5px solid #FFFFFF;
            }

            /* Override Streamlit button inside topbar to be exact dark pine green pill */
            .st-key-dash_add_tx button {
                background: #0D5C4E !important;
                background-color: #0D5C4E !important;
                border-color: #0D5C4E !important;
                color: #FFFFFF !important;
                border-radius: 999px !important;
                font-weight: 700 !important;
                font-family: 'DM Sans', sans-serif !important;
                padding: 9px 20px !important;
                font-size: 13.5px !important;
                box-shadow: 0 2px 8px rgba(13, 92, 78, 0.18) !important;
                transition: all 0.15s ease !important;
            }
            .st-key-dash_add_tx button:hover {
                background: #083D33 !important;
                background-color: #083D33 !important;
                border-color: #083D33 !important;
                color: #FFFFFF !important;
            }

            /* Period segmented control */
            div[data-testid="stButtonGroup"] {
                display: flex !important;
                justify-content: flex-end !important;
                align-items: flex-end !important;
                margin-bottom: 6px !important;
                width: 100% !important;
            }
            div[data-testid="stButtonGroup"] [role="radiogroup"] {
                background: #EEF2F0 !important;
                border-radius: 999px !important;
                padding: 3px !important;
                gap: 2px !important;
                border: 1px solid #E2E8F0 !important;
            }
            div[data-testid="stButtonGroup"] button {
                border-radius: 999px !important;
                border: none !important;
                padding: 6px 16px !important;
                font-family: 'DM Sans', sans-serif !important;
                font-size: 12.5px !important;
                font-weight: 500 !important;
                color: #64748B !important;
                background: transparent !important;
                background-color: transparent !important;
                min-height: 0 !important;
                height: auto !important;
                line-height: 1.2 !important;
                box-shadow: none !important;
                transition: all 0.15s ease !important;
            }
            div[data-testid="stButtonGroup"] button:hover {
                color: #0F172A !important;
                background: rgba(255, 255, 255, 0.5) !important;
                background-color: rgba(255, 255, 255, 0.5) !important;
                border: none !important;
            }
            div[data-testid="stButtonGroup"] button[data-selected="true"],
            div[data-testid="stButtonGroup"] button[aria-checked="true"],
            div[data-testid="stButtonGroup"] button[data-checked="true"],
            div[data-testid="stButtonGroup"] button[aria-selected="true"] {
                background: #FFFFFF !important;
                background-color: #FFFFFF !important;
                color: #0F172A !important;
                font-weight: 700 !important;
                box-shadow: 0 1px 4px rgba(0,0,0,0.06) !important;
                border: none !important;
            }

            .fw-period-pill-group {
                display: inline-flex;
                background: #EEF2F0;
                border-radius: 999px;
                padding: 3px;
                gap: 2px;
                margin-top: 14px;
            }
            .fw-period-pill {
                padding: 6px 15px;
                border-radius: 999px;
                font-family: 'DM Sans', sans-serif;
                font-size: 12.5px;
                font-weight: 500;
                color: #64748B;
                text-decoration: none !important;
                transition: all 0.15s ease;
            }
            .fw-period-pill.active {
                background: #FFFFFF;
                color: #0F172A;
                font-weight: 700;
                box-shadow: 0 1px 4px rgba(0,0,0,0.06);
            }

            /* Metric Cards Grid (2x2) */
            .fw-metrics-grid {
                display: grid;
                grid-template-columns: 1fr 1fr;
                gap: 18px;
                margin-bottom: 24px;
            }
            .fw-metric-hero-card {
                background: #0D5C4E;
                border-radius: 20px;
                padding: 22px 24px;
                display: flex;
                flex-direction: column;
                justify-content: space-between;
                min-height: 148px;
                box-shadow: 0 6px 20px rgba(13, 92, 78, 0.15);
                box-sizing: border-box;
            }
            .fw-metric-white-card {
                background: #FFFFFF;
                border: 1px solid #F1F5F9;
                border-radius: 20px;
                padding: 22px 24px;
                display: flex;
                flex-direction: column;
                justify-content: space-between;
                min-height: 148px;
                box-shadow: 0 2px 8px rgba(0,0,0,0.02);
                box-sizing: border-box;
            }
            .fw-metric-card-header {
                display: flex;
                justify-content: space-between;
                align-items: center;
                margin-bottom: 8px;
            }
            .fw-hero-label {
                font-family: 'DM Sans', sans-serif;
                font-size: 13.5px;
                font-weight: 600;
                color: rgba(255, 255, 255, 0.85);
            }
            .fw-white-label {
                font-family: 'DM Sans', sans-serif;
                font-size: 13.5px;
                font-weight: 600;
                color: #64748B;
            }
            .fw-hero-icon {
                width: 32px;
                height: 32px;
                background: rgba(255, 255, 255, 0.12);
                border-radius: 8px;
                display: flex;
                align-items: center;
                justify-content: center;
            }
            .fw-icon-mint {
                width: 30px;
                height: 30px;
                background: #E6F7F2;
                border-radius: 50%;
                display: flex;
                align-items: center;
                justify-content: center;
            }
            .fw-icon-coral {
                width: 30px;
                height: 30px;
                background: #FEE2E2;
                border-radius: 50%;
                display: flex;
                align-items: center;
                justify-content: center;
            }
            .fw-icon-lavender {
                width: 30px;
                height: 30px;
                background: #EDE9FE;
                border-radius: 50%;
                display: flex;
                align-items: center;
                justify-content: center;
            }
            .fw-hero-value {
                font-family: 'Manrope', sans-serif;
                font-size: 32px;
                font-weight: 800;
                color: #FFFFFF;
                letter-spacing: -0.5px;
                line-height: 1.1;
                margin-bottom: 8px;
            }
            .fw-white-value {
                font-family: 'Manrope', sans-serif;
                font-size: 30px;
                font-weight: 800;
                color: #0F172A;
                letter-spacing: -0.5px;
                line-height: 1.1;
                margin-bottom: 8px;
            }
            .fw-hero-trend {
                display: flex;
                align-items: center;
                gap: 5px;
                font-family: 'DM Sans', sans-serif;
                font-size: 12px;
                font-weight: 600;
                color: #6EE7B7;
            }
            .fw-trend-green {
                display: flex;
                align-items: center;
                gap: 5px;
                font-family: 'DM Sans', sans-serif;
                font-size: 12px;
                font-weight: 600;
                color: #0D5C4E;
            }
            .fw-trend-coral {
                display: flex;
                align-items: center;
                gap: 5px;
                font-family: 'DM Sans', sans-serif;
                font-size: 12px;
                font-weight: 600;
                color: #EF4444;
            }

            /* Section Cards */
            .fw-section-card {
                background: #FFFFFF;
                border: 1px solid #F1F5F9;
                border-radius: 20px;
                padding: 24px 28px;
                margin-bottom: 24px;
                box-shadow: 0 2px 10px rgba(0,0,0,0.02);
            }
            .fw-section-header {
                display: flex;
                justify-content: space-between;
                align-items: center;
                margin-bottom: 16px;
            }
            .fw-section-title-wrap {
                display: flex;
                flex-direction: column;
            }
            .fw-section-title {
                font-family: 'Manrope', sans-serif !important;
                font-size: 18px !important;
                font-weight: 800 !important;
                color: #0F172A !important;
                line-height: 1.2 !important;
                margin: 0 !important;
            }
            .fw-section-subtitle {
                font-family: 'DM Sans', sans-serif !important;
                font-size: 13px !important;
                color: #64748B !important;
                margin: 2px 0 0 0 !important;
            }
            .fw-section-link {
                font-family: 'DM Sans', sans-serif;
                font-size: 13px;
                font-weight: 700;
                color: #0D5C4E !important;
                text-decoration: none !important;
            }
            .fw-section-link:hover {
                text-decoration: underline !important;
            }

            /* Cash Flow Card Elements */
            .fw-cashflow-legend {
                display: flex;
                align-items: center;
                gap: 14px;
            }
            .fw-legend-dot-income {
                width: 8px;
                height: 8px;
                border-radius: 50%;
                background: #0D5C4E;
                display: inline-block;
                margin-right: 5px;
            }
            .fw-legend-dot-spend {
                width: 8px;
                height: 8px;
                border-radius: 50%;
                background: #F87171;
                display: inline-block;
                margin-right: 5px;
            }
            .fw-legend-text {
                font-family: 'DM Sans', sans-serif;
                font-size: 12px;
                color: #64748B;
                font-weight: 500;
            }
            .fw-net-callout {
                margin-bottom: 14px;
            }
            .fw-net-amount {
                font-family: 'Manrope', sans-serif;
                font-size: 24px;
                font-weight: 800;
                color: #0F172A;
                letter-spacing: -0.4px;
            }
            .fw-net-label {
                font-family: 'DM Sans', sans-serif;
                font-size: 13px;
                color: #64748B;
                font-weight: 500;
                margin-left: 6px;
            }

            /* Spending Legend Grid (2-Column Layout matching Mockup) */
            .fw-spending-legend-grid {
                display: grid;
                grid-template-columns: 1fr 1fr;
                gap: 12px 48px;
                max-width: 520px;
                margin: 20px auto 4px auto;
                padding-top: 18px;
                border-top: 1px solid #F1F5F9;
            }
            .fw-spending-legend-col {
                display: flex;
                flex-direction: column;
                gap: 12px;
            }
            .fw-spending-legend-item {
                display: flex;
                justify-content: space-between;
                align-items: center;
                font-family: 'DM Sans', sans-serif;
                font-size: 13.5px;
            }
            .fw-item-left {
                display: flex;
                align-items: center;
                gap: 8px;
                color: #475569;
                font-weight: 500;
            }
            .fw-dot {
                width: 8px;
                height: 8px;
                border-radius: 50%;
                display: inline-block;
            }
            .fw-item-amount {
                font-family: 'Manrope', sans-serif;
                font-weight: 700;
                color: #0F172A;
            }

            /* Recent Activity Rows */
            .fw-tx-row {
                display: flex;
                justify-content: space-between;
                align-items: center;
                padding: 14px 0;
                border-bottom: 1px solid #F8FAFC;
            }
            .fw-tx-row:last-child {
                border-bottom: none;
                padding-bottom: 4px;
            }
            .fw-tx-left {
                display: flex;
                align-items: center;
                gap: 14px;
            }
            .fw-tx-avatar {
                width: 38px;
                height: 38px;
                border-radius: 50%;
                display: flex;
                align-items: center;
                justify-content: center;
                font-family: 'Manrope', sans-serif;
                font-weight: 800;
                font-size: 14px;
            }
            .fw-tx-info {
                display: flex;
                flex-direction: column;
            }
            .fw-tx-name {
                font-family: 'Manrope', sans-serif;
                font-size: 14.5px;
                font-weight: 700;
                color: #0F172A;
            }
            .fw-tx-meta {
                font-family: 'DM Sans', sans-serif;
                font-size: 12px;
                color: #64748B;
                margin-top: 1px;
            }
            .fw-tx-amount-neg {
                font-family: 'Manrope', sans-serif;
                font-size: 14.5px;
                font-weight: 800;
                color: #0F172A;
            }
            .fw-tx-amount-pos {
                font-family: 'Manrope', sans-serif;
                font-size: 14.5px;
                font-weight: 800;
                color: #0D5C4E;
            }

            /* Goals List */
            .fw-goal-row {
                padding: 14px 0;
                border-bottom: 1px solid #F8FAFC;
            }
            .fw-goal-row:last-child {
                border-bottom: none;
            }
            .fw-goal-header {
                display: flex;
                justify-content: space-between;
                align-items: center;
                margin-bottom: 8px;
            }
            .fw-goal-left {
                display: flex;
                align-items: center;
                gap: 12px;
            }
            .fw-goal-name {
                font-family: 'Manrope', sans-serif;
                font-size: 14.5px;
                font-weight: 700;
                color: #0F172A;
            }
            .fw-goal-meta {
                font-family: 'DM Sans', sans-serif;
                font-size: 12px;
                color: #64748B;
            }
            .fw-goal-percent {
                font-family: 'Manrope', sans-serif;
                font-size: 14px;
                font-weight: 800;
                color: #0F172A;
            }
            .fw-goal-track {
                width: 100%;
                height: 8px;
                background: #F1F5F9;
                border-radius: 999px;
                overflow: hidden;
            }
            .fw-goal-fill-teal {
                height: 100%;
                background: #0D5C4E;
                border-radius: 999px;
            }
            .fw-goal-fill-coral {
                height: 100%;
                background: #EF4444;
                border-radius: 999px;
            }
            .fw-center-btn-wrap {
                display: flex;
                justify-content: center;
                padding-top: 16px;
                border-top: 1px solid #F1F5F9;
                margin-top: 12px;
            }
            .fw-view-goals-pill {
                display: inline-block;
                padding: 8px 24px;
                background: #FFFFFF;
                border: 1px solid #E2E8F0;
                border-radius: 999px;
                font-family: 'DM Sans', sans-serif;
                font-size: 13px;
                font-weight: 700;
                color: #0D5C4E !important;
                text-decoration: none !important;
                transition: all 0.15s ease;
            }
            .fw-view-goals-pill:hover {
                background: #F8FAFC;
                border-color: #CBD5E1;
            }

            @media (max-width: 768px) {
                .fw-metrics-grid {
                    grid-template-columns: 1fr;
                }
                .fw-spending-legend-grid {
                    grid-template-columns: 1fr 1fr;
                }
            }

            /* Bordered Streamlit containers styled as section cards */
            [class*="st-key-dash_card_"] {
                background: #FFFFFF !important;
                border: 1px solid #F1F5F9 !important;
                border-radius: 20px !important;
                padding: 22px 26px !important;
                box-shadow: 0 2px 10px rgba(0,0,0,0.02) !important;
            }
            .fw-trend-muted {
                font-family: 'DM Sans', sans-serif;
                font-size: 12px;
                font-weight: 600;
                color: #64748B;
            }
            .fw-empty-note {
                font-family: 'DM Sans', sans-serif;
                font-size: 13.5px;
                color: #64748B;
                padding: 8px 0 4px 0;
            }
            </style>
            """
        ),
        unsafe_allow_html=True,
    )

    # 4. Title row with the period switcher and a shortcut to add a transaction.
    title_left_col, title_right_col = st.columns([1.7, 1.3], vertical_alignment="bottom")
    with title_left_col:
        st.markdown(
            _clean_html(
                f"""
                <div class="fw-date-eyebrow">{date_eyebrow}</div>
                <h1 class="fw-dash-title">Your money snapshot</h1>
                <p class="fw-dash-subtitle">{period_subtitle}</p>
                """
            ),
            unsafe_allow_html=True,
        )
    with title_right_col:
        st.button("+ Add transaction", key="dash_add_tx", on_click=go_to, args=("transactions",))
        st.segmented_control(
            "Snapshot period",
            options=["Month", "30 days", "Year"],
            key=switcher_key,
            label_visibility="collapsed",
            required=True,
        )

    if frame.empty:
        with st.container(border=True, key="dash_card_empty"):
            _section_header("Your ledger is empty", "Add or import transactions to fill in this snapshot.")
            col_a, col_b = st.columns(2)
            col_a.button("Add or import transactions", key="dash_empty_tx", on_click=go_to, args=("transactions",), use_container_width=True)
            col_b.button("Load demo data in Settings", key="dash_empty_demo", on_click=go_to, args=("settings",), use_container_width=True)
        return

    if period_frame.empty:
        latest = frame["date"].max()
        st.info(
            f"No transactions fall in this period ({start:%d %b %Y} – {end:%d %b %Y}). "
            f"Your latest transaction is from {latest:%d %b %Y}; try the Year view or add recent transactions."
        )

    # 5. Four metric cards (2x2).
    balance_change = (
        f'<div class="fw-hero-trend"><span>{"+" if net_flow >= 0 else "-"}${abs(net_flow):,.2f} this {period_word}</span></div>'
    )
    if savings_rate is None:
        savings_value = "—"
        savings_trend = '<div class="fw-trend-muted"><span>No income recorded in this period</span></div>'
    elif prev_savings_rate is None:
        savings_value = f"{savings_rate:.1f}%"
        savings_trend = '<div class="fw-trend-muted"><span>No income in the previous period to compare</span></div>'
    else:
        points = savings_rate - prev_savings_rate
        css, color = ("fw-trend-green", "#0D5C4E") if points >= 0 else ("fw-trend-coral", "#EF4444")
        savings_value = f"{savings_rate:.1f}%"
        savings_trend = f'<div class="{css}">{_arrow(points >= 0, color)}<span>{abs(points):.1f} pts vs previous period</span></div>'

    st.markdown(
        _clean_html(
            f"""
            <div class="fw-metrics-grid">
              <div class="fw-metric-hero-card">
                <div class="fw-metric-card-header">
                  <span class="fw-hero-label">Total balance</span>
                  <div class="fw-hero-icon">
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                      <rect x="2" y="4" width="20" height="16" rx="3"></rect>
                      <path d="M16 12h.01"></path>
                      <path d="M2 10h20"></path>
                    </svg>
                  </div>
                </div>
                <div class="fw-hero-value">{"-" if balance < 0 else ""}${abs(balance):,.2f}</div>
                {balance_change}
              </div>
              <div class="fw-metric-white-card">
                <div class="fw-metric-card-header">
                  <span class="fw-white-label">Income</span>
                  <div class="fw-icon-mint">
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#0D5C4E" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                      <line x1="12" y1="5" x2="12" y2="19"></line>
                      <polyline points="19 12 12 19 5 12"></polyline>
                    </svg>
                  </div>
                </div>
                <div class="fw-white-value">${income:,.2f}</div>
                {_change_line(income, prev_income, good_when_up=True, label="period")}
              </div>
              <div class="fw-metric-white-card">
                <div class="fw-metric-card-header">
                  <span class="fw-white-label">Expenses</span>
                  <div class="fw-icon-coral">
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#EF4444" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                      <line x1="12" y1="19" x2="12" y2="5"></line>
                      <polyline points="5 12 12 5 19 12"></polyline>
                    </svg>
                  </div>
                </div>
                <div class="fw-white-value">${expenses:,.2f}</div>
                {_change_line(expenses, prev_expenses, good_when_up=False, label="period")}
              </div>
              <div class="fw-metric-white-card">
                <div class="fw-metric-card-header">
                  <span class="fw-white-label">Savings rate</span>
                  <div class="fw-icon-lavender">
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#7C3AED" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                      <circle cx="12" cy="12" r="10"></circle>
                      <path d="m16 8-8 8"></path>
                      <path d="M9 9h.01"></path>
                      <path d="M15 15h.01"></path>
                    </svg>
                  </div>
                </div>
                <div class="fw-white-value">{savings_value}</div>
                {savings_trend}
              </div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )

    # 6. Cash flow.
    with st.container(border=True, key="dash_card_cashflow"):
        _section_header("Cash flow", f"Income and spending, {start:%d %b} – {end:%d %b %Y}")
        st.markdown(
            _clean_html(
                f"""
                <div class="fw-net-callout">
                  <span class="fw-net-amount">{"+" if net_flow >= 0 else "-"}${abs(net_flow):,.2f}</span>
                  <span class="fw-net-label">net cash flow</span>
                </div>
                """
            ),
            unsafe_allow_html=True,
        )
        st.plotly_chart(_cash_flow_figure(period_frame, start, end, current_period), width="stretch", theme=None, config={"displayModeBar": False})

    # 7. Spending by category.
    with st.container(border=True, key="dash_card_spending"):
        _section_header("Spending", "By category", "Spending profile", "spending", key="spending")
        _render_spending(period_frame)

    # 8. Recent activity (latest transactions overall).
    with st.container(border=True, key="dash_card_recent"):
        _section_header("Recent activity", "Your latest transactions", "View all", "transactions", key="recent")
        _render_recent(frame, today)

    # 9. Goals.
    with st.container(border=True, key="dash_card_goals"):
        goals = _active_goals()
        _section_header("Goals", f"{len(goals)} active goal{'s' if len(goals) != 1 else ''}", "View all goals", "goals", key="goals")
        _render_goals(goals)


def _cash_flow_figure(period_frame: pd.DataFrame, start: date, end: date, period: str) -> go.Figure:
    figure = go.Figure()
    if period == "Year":
        months = pd.period_range(start=pd.Timestamp(start), end=pd.Timestamp(end), freq="M")
        grouped = (
            period_frame.assign(month=period_frame["date"].dt.to_period("M"))
            .pivot_table(index="month", columns="type", values="amount", aggfunc="sum", fill_value=0.0)
            .reindex(months, fill_value=0.0)
        ) if not period_frame.empty else pd.DataFrame(index=months)
        labels = [month.strftime("%b") for month in months]
        figure.add_bar(x=labels, y=grouped.get("income", pd.Series(0.0, index=months)).to_numpy(), name="Income", marker_color=INCOME_COLOR)
        figure.add_bar(x=labels, y=grouped.get("expense", pd.Series(0.0, index=months)).to_numpy(), name="Spending", marker_color=SPEND_COLOR)
        figure.update_layout(barmode="group", bargap=0.35)
    else:
        days = pd.date_range(start=pd.Timestamp(start), end=pd.Timestamp(end), freq="D")
        daily = (
            period_frame.assign(day=period_frame["date"].dt.normalize())
            .pivot_table(index="day", columns="type", values="amount", aggfunc="sum", fill_value=0.0)
            .reindex(days, fill_value=0.0)
        ) if not period_frame.empty else pd.DataFrame(index=days)
        income = daily.get("income", pd.Series(0.0, index=days)).cumsum()
        spending = daily.get("expense", pd.Series(0.0, index=days)).cumsum()
        figure.add_scatter(x=days, y=income.to_numpy(), name="Income (running total)", mode="lines", line=dict(color=INCOME_COLOR, width=3))
        figure.add_scatter(x=days, y=spending.to_numpy(), name="Spending (running total)", mode="lines", line=dict(color=SPEND_COLOR, width=2.4, dash="dash"))
    figure.update_layout(
        height=260,
        margin=dict(l=56, r=8, t=8, b=8),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="DM Sans, sans-serif", color="#64748B", size=12),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
        hovermode="x unified",
        xaxis=dict(showgrid=False),
        yaxis=dict(gridcolor="#F1F5F9", tickprefix="$", tickformat=",.0f", rangemode="tozero", automargin=True),
    )
    return figure


def _render_spending(period_frame: pd.DataFrame) -> None:
    expenses = period_frame.loc[period_frame["type"] == "expense"] if not period_frame.empty else period_frame
    if expenses.empty:
        st.markdown("<div class='fw-empty-note'>No spending recorded in this period.</div>", unsafe_allow_html=True)
        return
    by_category = expenses.groupby("category")["amount"].sum().sort_values(ascending=False)
    if len(by_category) > 5:
        top = by_category.iloc[:4]
        by_category = pd.concat([top, pd.Series({"Other": float(by_category.iloc[4:].sum())})])
    total = float(by_category.sum())
    colors = CATEGORY_COLORS[: len(by_category)]
    figure = go.Figure(
        go.Pie(
            labels=by_category.index.tolist(),
            values=by_category.to_numpy(),
            hole=0.68,
            sort=False,
            marker=dict(colors=colors),
            textinfo="none",
            hovertemplate="%{label}: $%{value:,.2f} (%{percent})<extra></extra>",
        )
    )
    figure.update_layout(
        height=240,
        showlegend=False,
        margin=dict(l=0, r=0, t=0, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
        annotations=[
            dict(text=f"<b>${total:,.0f}</b><br><span style='font-size:12px;color:#64748B'>Total spent</span>", x=0.5, y=0.5, showarrow=False, font=dict(family="Manrope, sans-serif", size=24, color="#0F172A"))
        ],
    )
    st.plotly_chart(figure, width="stretch", theme=None, config={"displayModeBar": False})
    items = [
        f"""<div class="fw-spending-legend-item">
        <span class="fw-item-left"><span class="fw-dot" style="background:{color};"></span>{html.escape(str(label))}</span>
        <span class="fw-item-amount">${amount:,.0f}</span></div>"""
        for (label, amount), color in zip(by_category.items(), colors)
    ]
    half = (len(items) + 1) // 2
    st.markdown(
        _clean_html(
            f"""
            <div class="fw-spending-legend-grid">
              <div class="fw-spending-legend-col">{''.join(items[:half])}</div>
              <div class="fw-spending-legend-col">{''.join(items[half:])}</div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )


def _render_recent(frame: pd.DataFrame, today: date) -> None:
    recent = frame.sort_values("date", ascending=False, kind="stable").head(5)
    rows = []
    for index, (_, row) in enumerate(recent.iterrows()):
        name = str(row.get("description") or row.get("category") or "Transaction").strip() or "Transaction"
        background, foreground = AVATAR_STYLES[index % len(AVATAR_STYLES)]
        is_income = row["type"] == "income"
        amount = float(row["amount"])
        rows.append(
            f"""<div class="fw-tx-row">
            <div class="fw-tx-left">
            <div class="fw-tx-avatar" style="background:{background};color:{foreground};">{html.escape(name[:1].upper())}</div>
            <div class="fw-tx-info">
            <span class="fw-tx-name">{html.escape(name)}</span>
            <span class="fw-tx-meta">{html.escape(str(row['category']))} · {_relative_day(row['date'].date(), today)}</span>
            </div></div>
            <div class="{'fw-tx-amount-pos' if is_income else 'fw-tx-amount-neg'}">{'+' if is_income else '-'}${amount:,.2f}</div>
            </div>"""
        )
    st.markdown(_clean_html("".join(rows)), unsafe_allow_html=True)


def _render_goals(goals: list[dict]) -> None:
    if not goals:
        st.markdown(
            "<div class='fw-empty-note'>No active goals yet. Plan one on the Goals page to track it here.</div>",
            unsafe_allow_html=True,
        )
        return
    rows = []
    for index, goal in enumerate(goals[:3]):
        current = float(goal.get("current_savings") or 0.0)
        target = float(goal.get("target_amount") or 0.0)
        percent = int(current / target * 100) if target > 0 else 0
        background, foreground = AVATAR_STYLES[index % len(AVATAR_STYLES)]
        fill = "fw-goal-fill-teal" if index % 2 == 0 else "fw-goal-fill-coral"
        name = str(goal.get("goal_name") or "Goal")
        deadline = goal.get("deadline_date")
        deadline_text = f" · by {pd.Timestamp(deadline):%b %Y}" if deadline else ""
        rows.append(
            f"""<div class="fw-goal-row">
            <div class="fw-goal-header">
            <div class="fw-goal-left">
            <div class="fw-tx-avatar" style="background:{background};color:{foreground};width:34px;height:34px;">{html.escape(name[:1].upper())}</div>
            <div><div class="fw-goal-name">{html.escape(name)}</div>
            <div class="fw-goal-meta">${current:,.0f} of ${target:,.0f}{deadline_text}</div></div>
            </div>
            <div class="fw-goal-percent">{percent}%</div>
            </div>
            <div class="fw-goal-track"><div class="{fill}" style="width:{min(100, max(0, percent))}%;"></div></div>
            </div>"""
        )
    st.markdown(_clean_html("".join(rows)), unsafe_allow_html=True)


def _active_goals() -> list[dict]:
    user_id = st.session_state.get("user_id")
    if not user_id:
        return []
    return get_user_goals(user_id, active_only=True)
