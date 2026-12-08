"""FinSight AI Streamlit application entry point."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
import html
import textwrap
from typing import Callable

import pandas as pd
import streamlit as st

from pages import (
	admin,
	authentication,
	budget_optimizer,
	dashboard,
	data_processing,
	goal_planner,
	integrated_guidance,
	model_evaluation,
	profile,
	purchase_advisor,
	risk_score,
	rule_advisor,
	settings,
	smart_categorization,
	spending_analysis,
	transactions,
	unusual_transactions,
)
from utils.auth import get_user_by_id, user_transactions_path
from utils.data_loader import load_transactions
from utils.navigation import DEFAULT_PAGE, PAGE_KEY, current_page, go_to, resolve_slug


st.set_page_config(
	page_title="FinSight AI | Personal Finance",
	page_icon=":material/insights:",
	layout="wide",
	initial_sidebar_state="expanded",
)


@dataclass(frozen=True)
class WorkspacePage:
	slug: str
	label: str
	icon: str
	section: str
	render: Callable[[dict, pd.DataFrame, object], None]
	admin_only: bool = False


# The sidebar architecture: one navigation list, grouped into sections.
WORKSPACE_PAGES: list[WorkspacePage] = [
	WorkspacePage("overview", "Overview", ":material/space_dashboard:", "Workspace",
		lambda user, frame, store: dashboard.render(frame, store)),
	WorkspacePage("transactions", "Transactions", ":material/receipt_long:", "Workspace",
		lambda user, frame, store: transactions.render(frame, store)),
	WorkspacePage("data", "Clean My Data", ":material/cleaning_services:", "Workspace",
		lambda user, frame, store: data_processing.render(frame)),
	WorkspacePage("spending", "Spending Profile", ":material/donut_large:", "Insights",
		lambda user, frame, store: spending_analysis.render(frame)),
	WorkspacePage("risk", "Risk Score", ":material/speed:", "Insights",
		lambda user, frame, store: risk_score.render(frame)),
	WorkspacePage("unusual", "Unusual Transactions", ":material/policy_alert:", "Insights",
		lambda user, frame, store: unusual_transactions.render(frame)),
	WorkspacePage("categorize", "Smart Categorization", ":material/sell:", "Insights",
		lambda user, frame, store: smart_categorization.render(frame)),
	WorkspacePage("buy", "Should I Buy This?", ":material/shopping_bag:", "Plan & decide",
		lambda user, frame, store: purchase_advisor.render(frame)),
	WorkspacePage("budget", "Budget Helper", ":material/account_balance_wallet:", "Plan & decide",
		lambda user, frame, store: budget_optimizer.render(frame)),
	WorkspacePage("rules", "Money Rules", ":material/rule:", "Plan & decide",
		lambda user, frame, store: rule_advisor.render(frame)),
	WorkspacePage("goals", "Goals", ":material/flag:", "Plan & decide",
		lambda user, frame, store: goal_planner.render(frame)),
	WorkspacePage("ai", "FinSight AI", ":material/auto_awesome:", "FinSight AI",
		lambda user, frame, store: integrated_guidance.render(frame)),
	WorkspacePage("settings", "Settings", ":material/settings:", "Account",
		lambda user, frame, store: settings.render(frame)),
	WorkspacePage("profile", "Profile", ":material/person:", "Account",
		lambda user, frame, store: profile.render(frame)),
	WorkspacePage("admin", "Admin Console", ":material/admin_panel_settings:", "Admin",
		lambda user, frame, store: admin.render(user, frame, store), admin_only=True),
	WorkspacePage("model-evaluation", "Model Evaluation", ":material/science:", "Admin",
		lambda user, frame, store: model_evaluation.render(frame), admin_only=True),
]
PAGES_BY_SLUG = {page.slug: page for page in WORKSPACE_PAGES}


def add_global_styles() -> None:
	st.markdown(
		textwrap.dedent(
			"""\
			<style>
			@import url('https://fonts.googleapis.com/css2?family=DM+Sans:ital,opsz,wght@0,9..40,400..700;1,9..40,400..700&family=Manrope:wght@500;600;700;800&display=swap');

			:root {
				--primary: #0F766E;
				--primary-dark: #0D5C4E;
				--primary-light: #E6F7F2;
				--background: #F8FAFC;
				--card: #FFFFFF;
				--border: #E2E8F0;
				--ink: #0F172A;
				--muted: #64748B;
			}
			html, body, [class*="css"] {
				font-family: 'DM Sans', sans-serif;
				color: var(--ink);
			}
			.stApp { background: var(--background) !important; }
			[data-testid="stHeader"] { background: transparent; }
			h1, h2, h3 { font-family: 'Manrope', sans-serif !important; letter-spacing: -0.3px; }

			/* Sidebar shell */
			[data-testid="stSidebar"] {
				background: #FFFFFF !important;
				border-right: 1px solid #F1F5F9 !important;
			}
			[data-testid="stSidebar"] > div:first-child {
				padding-top: 1.25rem !important;
			}
			[data-testid="stSidebarUserContent"] {
				padding-left: 1rem !important;
				padding-right: 1rem !important;
			}

			/* Brand lockup */
			.fs-sidebar-brand {
				display: inline-flex;
				align-items: center;
				gap: 10px;
				padding: 0 4px 6px 4px;
			}
			.fs-brand-icon-bars {
				width: 34px;
				height: 34px;
				background: #062820;
				border-radius: 9px;
				display: flex;
				align-items: flex-end;
				justify-content: center;
				gap: 3.5px;
				padding-bottom: 8px;
				box-sizing: border-box;
				box-shadow: 0 4px 12px rgba(6, 40, 32, 0.15);
			}
			.fs-brand-icon-bars span {
				width: 3.5px;
				background: #34D399;
				border-radius: 2px;
				display: inline-block;
			}
			.fs-brand-text {
				font-family: 'Manrope', sans-serif !important;
				font-weight: 800 !important;
				font-size: 19px !important;
				color: #0F172A !important;
				letter-spacing: -0.3px !important;
			}
			.fs-brand-text span { color: #0D5C4E; }
			.fs-sidebar-section-title {
				font-family: 'DM Sans', sans-serif;
				font-size: 11px;
				font-weight: 800;
				letter-spacing: 1.2px;
				color: #94A3B8;
				text-transform: uppercase;
				padding: 14px 0 4px 10px;
				line-height: 1.2;
			}

			/* Sidebar navigation buttons */
			.st-key-sidebar_nav { gap: 2px !important; }
			.st-key-sidebar_nav [data-testid="stMarkdownContainer"] { margin-bottom: 0 !important; }
			[data-testid="stSidebar"] [class*="st-key-nav_"] button {
				width: 100% !important;
				justify-content: flex-start !important;
				border: none !important;
				background: transparent !important;
				box-shadow: none !important;
				padding: 7px 12px !important;
				min-height: 0 !important;
				border-radius: 10px !important;
				color: #475569 !important;
				transition: background 0.15s ease;
			}
			[data-testid="stSidebar"] [class*="st-key-nav_"] button > div {
				justify-content: flex-start !important;
			}
			[data-testid="stSidebar"] [class*="st-key-nav_"] button p {
				font-family: 'DM Sans', sans-serif !important;
				font-size: 14px !important;
				font-weight: 500 !important;
			}
			[data-testid="stSidebar"] [class*="st-key-nav_"] button:hover {
				background: #F1F5F9 !important;
				color: #0F172A !important;
			}
			[data-testid="stSidebar"] [class*="st-key-nav_"] button[data-testid="stBaseButton-primary"] {
				background: #E6F7F2 !important;
				color: #0D5C4E !important;
			}
			[data-testid="stSidebar"] [class*="st-key-nav_"] button[data-testid="stBaseButton-primary"] p {
				font-weight: 700 !important;
			}

			/* Sidebar insight card */
			.fs-sidebar-insight-card {
				background: #EBF9F4;
				border: 1px solid #D1F2E7;
				border-radius: 16px;
				padding: 14px 16px;
				margin: 16px 0 4px 0;
			}
			.fs-insight-title {
				font-family: 'Manrope', sans-serif;
				font-size: 13.5px;
				font-weight: 800;
				color: #0A251E;
				margin-bottom: 3px;
			}
			.fs-insight-desc {
				font-family: 'DM Sans', sans-serif;
				font-size: 12px;
				color: #475569;
				line-height: 1.4;
			}

			/* Sidebar user card */
			.fs-sidebar-user-card {
				display: flex;
				align-items: center;
				gap: 10px;
				padding: 12px 8px 4px 8px;
				border-top: 1px solid #F1F5F9;
				margin-top: 12px;
			}
			.fs-sidebar-user-avatar {
				width: 36px;
				height: 36px;
				border-radius: 50%;
				background: #0D5C4E;
				color: #FFFFFF;
				font-family: 'Manrope', sans-serif;
				font-weight: 800;
				font-size: 13px;
				display: flex;
				align-items: center;
				justify-content: center;
				flex-shrink: 0;
			}
			.fs-sidebar-user-name {
				font-family: 'Manrope', sans-serif;
				font-size: 13.5px;
				font-weight: 700;
				color: #0F172A;
				line-height: 1.2;
			}
			.fs-sidebar-user-role {
				font-family: 'DM Sans', sans-serif;
				font-size: 11px;
				color: #64748B;
			}

			/* Sign out ghost button */
			.st-key-signout button {
				background: transparent !important;
				border: 1px solid #F1F5F9 !important;
				color: #94A3B8 !important;
				border-radius: 10px !important;
				box-shadow: none !important;
			}
			.st-key-signout button p { font-size: 12px !important; font-weight: 600 !important; }
			.st-key-signout button:hover {
				background: #FEE2E2 !important;
				border-color: #FECACA !important;
				color: #EF4444 !important;
			}

			/* Placeholder card used by pages whose model is not connected yet */
			.fs-placeholder-card {
				border: 1px dashed #94A3B8;
				background: #FFFFFF;
				border-radius: 16px;
				padding: 18px 22px;
				margin: 8px 0 18px 0;
			}
			.fs-placeholder-badge {
				display: inline-block;
				font: 800 10.5px 'DM Sans', sans-serif;
				letter-spacing: 1px;
				text-transform: uppercase;
				color: #92400E;
				background: #FEF3C7;
				border-radius: 999px;
				padding: 3px 10px;
				margin-bottom: 8px;
			}
			.fs-placeholder-title {
				font: 800 17px 'Manrope', sans-serif;
				color: #0F172A;
				margin-bottom: 4px;
			}
			.fs-placeholder-body {
				font: 400 13.5px/1.5 'DM Sans', sans-serif;
				color: #475569;
			}
			</style>
			"""
		),
		unsafe_allow_html=True,
	)


def main() -> None:
	add_global_styles()
	app_page = st.Page(_route_app, title="FinSight AI", url_path="home", default=True)
	st.navigation([app_page], position="hidden").run()


def _route_app() -> None:
	user_id = st.session_state.get("user_id") or st.query_params.get("u")
	active_user_id = st.session_state.get("_active_user_id")
	if user_id != active_user_id:
		st.session_state.clear()
		if user_id:
			st.session_state["user_id"] = user_id
			st.session_state["_active_user_id"] = user_id
	user = get_user_by_id(user_id) if user_id else None
	if user is None:
		st.session_state.pop("user_id", None)
		st.session_state.pop("user_role", None)
		if "u" in st.query_params:
			del st.query_params["u"]
		_render_public_app()
		return
	st.session_state["user_id"] = user["user_id"]
	st.session_state["_active_user_id"] = user["user_id"]
	st.session_state["user_role"] = user["role"]
	if st.query_params.get("u") != user["user_id"]:
		st.query_params["u"] = user["user_id"]

	try:
		store_path = user_transactions_path(user["user_id"])
		frame = load_transactions(store_path)
	except (OSError, ValueError) as error:
		st.error(f"Could not load this account's transaction ledger: {error}")
		st.stop()

	is_admin = user.get("role") == "admin"
	visible_pages = [page for page in WORKSPACE_PAGES if is_admin or not page.admin_only]
	visible_slugs = {page.slug for page in visible_pages}

	# Deep links: ?nav=<slug> selects a page once, then the parameter is consumed.
	query_nav = resolve_slug(st.query_params.get("nav"))
	if query_nav:
		if query_nav in visible_slugs:
			go_to(query_nav)
		elif query_nav in PAGES_BY_SLUG:
			st.session_state["_nav_notice"] = "That page is only available to administrators."
		del st.query_params["nav"]

	selected = resolve_slug(current_page())
	if selected not in visible_slugs:
		if selected in PAGES_BY_SLUG:
			st.session_state["_nav_notice"] = "That page is only available to administrators."
		selected = DEFAULT_PAGE
	st.session_state[PAGE_KEY] = selected

	_render_sidebar(user, frame, visible_pages, selected)

	notice = st.session_state.pop("_nav_notice", None)
	if notice:
		st.warning(notice)
	PAGES_BY_SLUG[selected].render(user, frame, store_path)


def _render_sidebar(user: dict, frame: pd.DataFrame, pages: list[WorkspacePage], selected: str) -> None:
	with st.sidebar:
		st.markdown(
			textwrap.dedent(
				"""\
				<div class="fs-sidebar-brand">
				  <div class="fs-brand-icon-bars">
				    <span style="height: 10px;"></span>
				    <span style="height: 18px;"></span>
				    <span style="height: 14px;"></span>
				  </div>
				  <span class="fs-brand-text">FinSight <span>AI</span></span>
				</div>
				"""
			),
			unsafe_allow_html=True,
		)

		with st.container(key="sidebar_nav"):
			section = None
			for page in pages:
				if page.section != section:
					section = page.section
					st.markdown(
						f"<div class='fs-sidebar-section-title'>{html.escape(section)}</div>",
						unsafe_allow_html=True,
					)
				st.button(
					page.label,
					key=f"nav_{page.slug}",
					icon=page.icon,
					type="primary" if page.slug == selected else "tertiary",
					use_container_width=True,
					on_click=go_to,
					args=(page.slug,),
				)

		insight = _sidebar_insight(frame)
		if insight:
			title, body = insight
			st.markdown(
				f"<div class='fs-sidebar-insight-card'><div class='fs-insight-title'>{html.escape(title)}</div>"
				f"<div class='fs-insight-desc'>{html.escape(body)}</div></div>",
				unsafe_allow_html=True,
			)

		display_name = str(user.get("display_name") or user.get("email") or "Account")
		initials = "".join(part[0] for part in display_name.split()[:2]).upper() or display_name[:2].upper()
		role_label = "Administrator" if user.get("role") == "admin" else "Personal account"
		st.markdown(
			f"""<div class="fs-sidebar-user-card">
			<div class="fs-sidebar-user-avatar">{html.escape(initials)}</div>
			<div><div class="fs-sidebar-user-name">{html.escape(display_name)}</div>
			<div class="fs-sidebar-user-role">{role_label}</div></div></div>""",
			unsafe_allow_html=True,
		)

		if st.button("Sign out", key="signout", use_container_width=True):
			st.query_params.clear()
			for key in list(st.session_state.keys()):
				del st.session_state[key]
			st.rerun()


def _sidebar_insight(frame: pd.DataFrame) -> tuple[str, str] | None:
	"""A one-line fact computed from this month's ledger (no canned text)."""
	if frame.empty or not {"date", "type", "amount", "category"}.issubset(frame.columns):
		return None
	expenses = frame.loc[frame["type"] == "expense"]
	if expenses.empty:
		return None
	today = date.today()
	this_month = expenses.loc[expenses["date"].dt.to_period("M") == pd.Period(today, "M")]
	if this_month.empty:
		latest = expenses["date"].max()
		return (
			"This month",
			f"No spending recorded yet this month. Your latest expense is from {latest:%d %b %Y}.",
		)
	by_category = this_month.groupby("category")["amount"].sum().sort_values(ascending=False)
	top_category, top_amount = by_category.index[0], float(by_category.iloc[0])
	share = top_amount / float(by_category.sum()) if by_category.sum() else 0.0
	return (
		"This month",
		f"{top_category} is your largest expense so far: ${top_amount:,.0f} ({share:.0%} of spending).",
	)


def _render_public_app() -> None:
	# Signed-out pages have no sidebar; hide the frame Streamlit keeps after sign-out.
	st.markdown(
		"<style>[data-testid='stSidebar'], [data-testid='stSidebarCollapsedControl'] { display: none !important; }</style>",
		unsafe_allow_html=True,
	)
	query_auth = st.query_params.get("auth")
	if query_auth in ("login", "register"):
		st.session_state["auth_view"] = query_auth
		st.query_params.clear()
	elif query_auth == "welcome":
		st.session_state["auth_view"] = "welcome"
		st.query_params.clear()

	def authenticate(profile_data: dict) -> None:
		st.session_state["user_id"] = profile_data["user_id"]
		st.query_params["u"] = profile_data["user_id"]
		user_transactions_path(profile_data["user_id"])
		st.rerun()

	def open_login() -> None:
		st.session_state["auth_view"] = "login"
		st.query_params.clear()

	def open_register() -> None:
		st.session_state["auth_view"] = "register"
		st.query_params.clear()

	def open_landing() -> None:
		st.session_state["auth_view"] = "welcome"
		st.query_params.clear()
		st.rerun()

	auth_view = st.session_state.get("auth_view", "welcome")
	if auth_view == "login":
		authentication.render_login(authenticate, open_register, open_landing)
	elif auth_view == "register":
		authentication.render_register(authenticate, open_login, open_landing)
	else:
		authentication.render_landing(authenticate, open_login, open_register)


if __name__ == "__main__":
	main()
