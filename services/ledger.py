"""Ledger calculations: Overview figures, CSV mapping, rule checks and model inputs.

Nothing here imports Streamlit, so both the API and the legacy Streamlit pages use it.
"""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd

PERIODS = ("Month", "30days", "Year")
PERIOD_FROM_PREFERENCE = {"This month": "Month", "Last 30 days": "30days", "Year to date": "Year", "Custom": "Month"}
PREFERENCE_FROM_PERIOD = {"Month": "This month", "30days": "Last 30 days", "Year": "Year to date"}


# ---------------------------------------------------------------- Overview

def period_bounds(period: str, today: date) -> tuple[date, date, date, date]:
    """Current window (start, end) and the previous window of the same length."""
    if period in {"30days", "30 days"}:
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


def window(frame: pd.DataFrame, start: date, end: date) -> pd.DataFrame:
    if frame.empty or "date" not in frame:
        return frame.iloc[0:0]
    days = frame["date"].dt.date
    return frame.loc[(days >= start) & (days <= end)]


def totals(frame: pd.DataFrame) -> tuple[float, float]:
    if frame.empty:
        return 0.0, 0.0
    income = float(frame.loc[frame["type"] == "income", "amount"].sum())
    expenses = float(frame.loc[frame["type"] == "expense", "amount"].sum())
    return income, expenses


def cash_flow_series(period_frame: pd.DataFrame, start: date, end: date, period: str) -> dict:
    """Running daily totals for Month / 30 days, monthly bars for Year."""
    if period == "Year":
        months = pd.period_range(start=pd.Timestamp(start), end=pd.Timestamp(end), freq="M")
        grouped = (
            period_frame.assign(month=period_frame["date"].dt.to_period("M"))
            .pivot_table(index="month", columns="type", values="amount", aggfunc="sum", fill_value=0.0)
            .reindex(months, fill_value=0.0)
            if not period_frame.empty
            else pd.DataFrame(index=months)
        )
        income = grouped.get("income", pd.Series(0.0, index=months))
        spending = grouped.get("expense", pd.Series(0.0, index=months))
        points = [
            {"label": month.strftime("%b"), "income": round(float(i), 2), "spending": round(float(s), 2)}
            for month, i, s in zip(months, income, spending)
        ]
        return {"kind": "monthly", "points": points}

    days = pd.date_range(start=pd.Timestamp(start), end=pd.Timestamp(end), freq="D")
    daily = (
        period_frame.assign(day=period_frame["date"].dt.normalize())
        .pivot_table(index="day", columns="type", values="amount", aggfunc="sum", fill_value=0.0)
        .reindex(days, fill_value=0.0)
        if not period_frame.empty
        else pd.DataFrame(index=days)
    )
    income = daily.get("income", pd.Series(0.0, index=days)).cumsum()
    spending = daily.get("expense", pd.Series(0.0, index=days)).cumsum()
    points = [
        {"label": day.strftime("%Y-%m-%d"), "income": round(float(i), 2), "spending": round(float(s), 2)}
        for day, i, s in zip(days, income, spending)
    ]
    return {"kind": "cumulative", "points": points}


def spending_breakdown(period_frame: pd.DataFrame) -> list[dict]:
    expenses = period_frame.loc[period_frame["type"] == "expense"] if not period_frame.empty else period_frame
    if expenses.empty:
        return []
    by_category = expenses.groupby("category")["amount"].sum().sort_values(ascending=False)
    # Six slices at most (top five + Other) so the Overview radar is a full hexagon.
    if len(by_category) > 6:
        top = by_category.iloc[:5]
        by_category = pd.concat([top, pd.Series({"Other": float(by_category.iloc[5:].sum())})])
    return [{"category": str(name), "amount": round(float(amount), 2)} for name, amount in by_category.items()]


def recent_transactions(frame: pd.DataFrame, count: int = 5) -> list[dict]:
    if frame.empty:
        return []
    recent = frame.sort_values("date", ascending=False, kind="stable").head(count)
    return [transaction_record(row) for _, row in recent.iterrows()]


def transaction_record(row: pd.Series) -> dict:
    when = row.get("date")
    return {
        "transaction_id": str(row.get("transaction_id")),
        "date": when.strftime("%Y-%m-%d") if pd.notna(when) else None,
        "type": None if pd.isna(row.get("type")) else str(row.get("type")),
        "category": None if pd.isna(row.get("category")) else str(row.get("category")),
        "amount": None if pd.isna(row.get("amount")) else round(float(row.get("amount")), 2),
        "description": None if pd.isna(row.get("description")) else str(row.get("description")),
    }


WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def weekday_activity(period_frame: pd.DataFrame) -> list[dict]:
    """Transactions and spending per weekday (Mon..Sun) inside the period."""
    counts = [0] * 7
    spending = [0.0] * 7
    if not period_frame.empty:
        days = period_frame["date"].dt.day_of_week
        for day, n in days.value_counts().items():
            counts[int(day)] = int(n)
        expenses = period_frame.loc[period_frame["type"] == "expense"]
        for day, amount in expenses.groupby(expenses["date"].dt.day_of_week)["amount"].sum().items():
            spending[int(day)] = round(float(amount), 2)
    return [{"day": name, "count": counts[i], "spending": spending[i]} for i, name in enumerate(WEEKDAYS)]


def monthly_trend(frame: pd.DataFrame, months: int = 6) -> list[dict]:
    """Income, spending and savings rate for the last `months` months ending at the latest recorded month."""
    if frame.empty or "date" not in frame or frame["date"].isna().all():
        return []
    last = frame["date"].max().to_period("M")
    periods = pd.period_range(end=last, periods=months, freq="M")
    by_month = frame.assign(month=frame["date"].dt.to_period("M"))
    rows = []
    for month in periods:
        income, spending = totals(by_month.loc[by_month["month"] == month])
        rows.append({
            "month": month.start_time.strftime("%Y-%m-%d"),
            "income": round(income, 2),
            "spending": round(spending, 2),
            "savings_rate": (income - spending) / income if income > 0 else None,
        })
    return rows


def default_period(frame: pd.DataFrame, preferred: str, today: date) -> str:
    """The preferred period, or the shortest one that has rows when the preferred one is empty.

    Stops the Overview opening on an all-zero view when the ledger's latest rows are older
    than the preferred window. Returns the preferred period when nothing has rows.
    """
    if frame.empty or "date" not in frame:
        return preferred
    for candidate in (preferred, *PERIODS):
        start, end, _, _ = period_bounds(candidate, today)
        if not window(frame, start, end).empty:
            return candidate
    return preferred


def month_insight(frame: pd.DataFrame, today: date) -> dict | None:
    """A one-line fact about the current month, or the latest month with spending (no canned text)."""
    if frame.empty or not {"date", "type", "amount", "category"}.issubset(frame.columns):
        return None
    expenses = frame.loc[frame["type"] == "expense"]
    if expenses.empty:
        return None
    months = expenses["date"].dt.to_period("M")
    current = pd.Period(today, "M")
    if (months == current).any():
        month, title, verb = current, "This month", "is your largest expense so far"
    else:
        month = months.max()
        title, verb = f"Latest month · {month.strftime('%b %Y')}", "was your largest expense"
    by_category = expenses.loc[months == month].groupby("category")["amount"].sum().sort_values(ascending=False)
    top_category, top_amount = by_category.index[0], float(by_category.iloc[0])
    share = top_amount / float(by_category.sum()) if by_category.sum() else 0.0
    return {"title": title, "text": f"{top_category} {verb}: ${top_amount:,.0f} ({share:.0%} of spending)."}


def overview(frame: pd.DataFrame, period: str, today: date, initial_balance: float, goals: list[dict], fallback_from: str | None = None) -> dict:
    if period not in PERIODS:
        period = "Month"
    start, end, prev_start, prev_end = period_bounds(period, today)
    period_frame = window(frame, start, end)
    previous_frame = window(frame, prev_start, prev_end)
    income, expenses = totals(period_frame)
    prev_income, prev_expenses = totals(previous_frame)
    lifetime_income, lifetime_expenses = totals(frame)
    savings_rate = (income - expenses) / income if income > 0 else None
    prev_savings_rate = (prev_income - prev_expenses) / prev_income if prev_income > 0 else None
    latest = frame["date"].max() if not frame.empty else None
    return {
        "period": period,
        "fallback_from": fallback_from if fallback_from and fallback_from != period else None,
        "today": today.isoformat(),
        "start": start.isoformat(),
        "end": end.isoformat(),
        "previous_start": prev_start.isoformat(),
        "previous_end": prev_end.isoformat(),
        "ledger_rows": int(len(frame)),
        "latest_transaction": latest.strftime("%Y-%m-%d") if latest is not None and pd.notna(latest) else None,
        "period_rows": int(len(period_frame)),
        "previous_rows": int(len(previous_frame)),
        "weekday": weekday_activity(period_frame),
        "trend": monthly_trend(frame),
        "balance": round(initial_balance + lifetime_income - lifetime_expenses, 2),
        "initial_balance": round(initial_balance, 2),
        "income": round(income, 2),
        "expenses": round(expenses, 2),
        "net_flow": round(income - expenses, 2),
        "savings_rate": savings_rate,
        "previous": {
            "income": round(prev_income, 2),
            "expenses": round(prev_expenses, 2),
            "net_flow": round(prev_income - prev_expenses, 2),
            "savings_rate": prev_savings_rate,
        },
        "cash_flow": cash_flow_series(period_frame, start, end, period),
        "spending": spending_breakdown(period_frame),
        "recent": recent_transactions(frame, count=6),
        "goals": [
            {
                "goal_id": goal["goal_id"],
                "goal_name": goal["goal_name"],
                "target_amount": float(goal["target_amount"]),
                "current_savings": float(goal["current_savings"]),
                "deadline_date": goal["deadline_date"],
            }
            for goal in goals[:3]
        ],
        "insight": month_insight(frame, today),
    }


# ---------------------------------------------------------------- CSV mapping

AUTO_TYPE = "(Auto: positive = Income, negative = Expense)"
ALL_EXPENSES = "(All Expenses)"
ALL_INCOME = "(All Income)"
INFER_CATEGORY = "(Infer from Description)"
DEFAULT_CATEGORY = "(Default: Other/Food)"
STANDARD_COLUMNS = {"date", "type", "category", "amount", "description"}


def suggest_mapping(columns: list[str]) -> dict:
    """Best-guess column choices for a custom bank export."""

    def find(candidates: list[str]) -> str:
        for column in columns:
            lowered = str(column).strip().casefold()
            if any(candidate in lowered for candidate in candidates):
                return column
        return columns[0] if columns else ""

    type_column = next(
        (c for c in columns if any(t in str(c).casefold() for t in ["type", "flow", "cr/dr", "transaction_type"])),
        AUTO_TYPE,
    )
    category_column = next(
        (c for c in columns if any(t in str(c).casefold() for t in ["cat", "tag", "label", "group"])),
        INFER_CATEGORY,
    )
    return {
        "date": find(["date", "time", "day", "posted", "trans"]),
        "amount": find(["amount", "total", "cost", "sum", "debit", "price", "val"]),
        "description": find(["desc", "memo", "payee", "name", "narrative", "merchant", "detail"]),
        "type": type_column,
        "category": category_column,
    }


def build_mapped_transactions(
    df: pd.DataFrame,
    date_col: str,
    amount_col: str,
    type_col: str,
    category_col: str,
    desc_col: str,
) -> pd.DataFrame:
    result = pd.DataFrame()
    result["date"] = pd.to_datetime(df[date_col], errors="coerce").dt.strftime("%Y-%m-%d")
    result["date"] = result["date"].fillna(date.today().strftime("%Y-%m-%d"))

    cleaned_amounts = (
        df[amount_col].astype(str).str.replace("$", "", regex=False).str.replace(",", "", regex=False).str.strip()
    )
    numeric_amounts = pd.to_numeric(cleaned_amounts, errors="coerce").astype(float)

    if type_col == AUTO_TYPE:
        result["type"] = numeric_amounts.apply(lambda val: "income" if pd.notna(val) and val > 0 else "expense")
    elif type_col == ALL_EXPENSES:
        result["type"] = "expense"
    elif type_col == ALL_INCOME:
        result["type"] = "income"
    else:
        raw_types = df[type_col].astype(str).str.strip().str.lower()
        result["type"] = raw_types.apply(
            lambda val: "income" if any(w in val for w in ["in", "cr", "deposit", "salary", "pay"]) else "expense"
        )
    result["amount"] = numeric_amounts.abs()
    result["amount"] = result["amount"].fillna(0.01)
    result.loc[result["amount"] <= 0, "amount"] = 0.01

    result["description"] = df[desc_col].astype(str).str.strip().replace("", "Imported transaction")

    if category_col == DEFAULT_CATEGORY:
        result["category"] = result["type"].apply(lambda t: "Salary" if t == "income" else "Food")
    elif category_col == INFER_CATEGORY:
        result["category"] = [infer_category(d, t) for d, t in zip(result["description"], result["type"])]
    else:
        result["category"] = df[category_col].astype(str).str.strip()

    return result[["date", "type", "category", "amount", "description"]]


def infer_category(desc: str, transaction_type: str) -> str:
    """Keyword fallback used when the text classifier is unavailable or unsure."""
    desc_lower = desc.casefold()
    if transaction_type == "income":
        if any(w in desc_lower for w in ["salary", "payroll", "wage", "paycheck"]):
            return "Salary"
        if any(w in desc_lower for w in ["freelance", "contract", "client", "upwork", "fiverr"]):
            return "Freelance"
        if any(w in desc_lower for w in ["div", "invest", "stock", "interest", "yield"]):
            return "Investment"
        return "Salary"
    if any(w in desc_lower for w in ["rent", "mortgage", "power", "electric", "water", "utility", "lease"]):
        return "Housing"
    if any(w in desc_lower for w in ["food", "grocer", "market", "cafe", "restaurant", "dining", "uber eats", "doordash"]):
        return "Food"
    if any(w in desc_lower for w in ["transit", "subway", "metro", "gas", "fuel", "uber", "lyft", "parking"]):
        return "Transportation"
    if any(w in desc_lower for w in ["health", "doctor", "pharmacy", "medical", "clinic", "dental"]):
        return "Health"
    if any(w in desc_lower for w in ["tuition", "school", "book", "course", "class", "college", "udemy"]):
        return "Education"
    if any(w in desc_lower for w in ["movie", "game", "netflix", "spotify", "ticket", "cinema", "entertainment"]):
        return "Entertainment"
    return "Food"


# ---------------------------------------------------------------- Unusual transactions (rule check)

MIN_PRIOR_PAYMENTS = 3


def repeat_cost_spikes(frame: pd.DataFrame, multiplier: float) -> pd.DataFrame:
    """Expenses at least ``multiplier`` times the median of earlier payments with the same description."""
    expenses = frame.loc[frame["type"] == "expense", ["date", "description", "category", "amount"]].copy()
    if expenses.empty:
        return expenses.assign(usual_amount=pd.Series(dtype=float), times_usual=pd.Series(dtype=float))
    expenses["key"] = expenses["description"].fillna("").astype(str).str.strip().str.casefold()
    expenses = expenses.loc[expenses["key"] != ""].sort_values("date", kind="stable")
    rows = []
    for _, group in expenses.groupby("key", sort=False):
        amounts = group["amount"].astype(float).tolist()
        for position in range(MIN_PRIOR_PAYMENTS, len(group)):
            usual = float(pd.Series(amounts[:position]).median())
            current = amounts[position]
            if usual > 0 and current >= multiplier * usual:
                record = group.iloc[position]
                rows.append(
                    {
                        "date": record["date"],
                        "description": record["description"],
                        "category": record["category"],
                        "amount": current,
                        "usual_amount": usual,
                        "times_usual": current / usual,
                    }
                )
    result = pd.DataFrame(rows, columns=["date", "description", "category", "amount", "usual_amount", "times_usual"])
    return result.sort_values("date", ascending=False)


def repeat_payment_count(frame: pd.DataFrame) -> int:
    """How many distinct descriptions have enough history for the rule to check."""
    expenses = frame.loc[frame["type"] == "expense"]
    if expenses.empty:
        return 0
    keys = expenses["description"].fillna("").astype(str).str.strip().str.casefold()
    counts = keys.loc[keys != ""].value_counts()
    return int((counts > MIN_PRIOR_PAYMENTS).sum())


# ---------------------------------------------------------------- Smart Categorization (ledger stats)

UNCATEGORIZED = {"", "other", "uncategorized", "unknown", "misc", "miscellaneous", "nan", "none"}


def needs_review(category: pd.Series) -> pd.Series:
    return category.fillna("").astype(str).str.strip().str.casefold().isin(UNCATEGORIZED)


def categorization_summary(frame: pd.DataFrame) -> dict:
    if frame.empty or "description" not in frame:
        return {"transactions": 0, "distinct_descriptions": 0, "categories_in_use": 0, "need_category": 0, "by_category": [], "waiting": []}
    ledger = frame.copy()
    ledger["description"] = ledger["description"].fillna("").astype(str)
    review = needs_review(ledger["category"])
    by_category = (
        ledger.loc[~review]
        .groupby(["type", "category"], as_index=False)
        .agg(transactions=("description", "size"), distinct_descriptions=("description", "nunique"))
        .sort_values(["type", "transactions"], ascending=[True, False])
    )
    waiting = ledger.loc[review].sort_values("date", ascending=False)
    return {
        "transactions": int(len(ledger)),
        "distinct_descriptions": int(ledger["description"].str.strip().str.casefold().nunique()),
        "categories_in_use": int(ledger.loc[~review, "category"].nunique()),
        "need_category": int(review.sum()),
        "by_category": by_category.to_dict(orient="records"),
        "waiting": [transaction_record(row) for _, row in waiting.iterrows()],
    }


# ---------------------------------------------------------------- Risk Score (model inputs only)

STATUS_OPTIONS = ["Paid on time", "1 month late", "2 months late", "3+ months late"]
STATUS_DELAY = {option: index for index, option in enumerate(STATUS_OPTIONS)}
RISK_MONTHS = 6


def risk_prefill(monthly_expenses: pd.Series, today: date) -> list[dict]:
    """Last six months of spending, oldest first. Bills approximate card bills; the user edits them."""
    months = pd.period_range(end=pd.Period(today, "M"), periods=RISK_MONTHS, freq="M")
    expenses = monthly_expenses.reindex(months, fill_value=0.0).astype(float) if not monthly_expenses.empty else pd.Series(0.0, index=months)
    return [
        {"month": month.strftime("%b %Y"), "bill": round(float(value), 2), "paid": round(float(value), 2), "status": STATUS_OPTIONS[0]}
        for month, value in zip(months, expenses)
    ]


def risk_features(limit: float, bills: list[float], paid: list[float], statuses: list[str]) -> dict[str, float]:
    """The same row-wise features the offline model is trained on (see ml/features.py)."""
    bill_series = pd.Series(bills, dtype=float).clip(lower=0)
    paid_series = pd.Series(paid, dtype=float).clip(lower=0)
    delays = pd.Series([STATUS_DELAY.get(s, 0) for s in statuses], dtype=int)
    utilisation = bill_series / limit if limit > 0 else bill_series * 0
    billed = float(bill_series.sum())
    steps = pd.Series(range(len(bill_series)), dtype=float)
    slope = float(steps.cov(bill_series.reset_index(drop=True)) / steps.var()) if len(bill_series) > 1 else 0.0
    return {
        "Latest utilisation": float(utilisation.iloc[-1]) if len(utilisation) else 0.0,
        "Average utilisation": float(utilisation.mean()) if len(utilisation) else 0.0,
        "Peak utilisation": float(utilisation.max()) if len(utilisation) else 0.0,
        "Payment ratio": min(float(paid_series.sum()) / billed, 2.0) if billed > 0 else 1.0,
        "Bill trend (per month, share of limit)": slope / limit if limit > 0 else 0.0,
        "Late months": int((delays > 0).sum()),
        "Longest delay (months)": int(delays.max()) if len(delays) else 0,
        "Months paid in full": int((paid_series >= bill_series).sum()),
    }
