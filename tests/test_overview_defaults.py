"""Overview default-period fallback and the sidebar insight."""

from datetime import date

import pandas as pd

from services.ledger import default_period, month_insight, overview

TODAY = date(2026, 12, 8)


def _ledger(*rows):
    return pd.DataFrame(
        [{"date": pd.Timestamp(d), "type": t, "category": c, "amount": a, "description": c} for d, t, c, a in rows]
    )


def test_default_period_keeps_preferred_when_it_has_rows():
    frame = _ledger(("2026-12-02", "expense", "Food", 20.0))
    assert default_period(frame, "Month", TODAY) == "Month"


def test_default_period_falls_back_to_shortest_period_with_rows():
    frame = _ledger(("2026-11-20", "expense", "Food", 20.0))  # last month, inside the 30-day window
    assert default_period(frame, "Month", TODAY) == "30days"
    old = _ledger(("2026-09-28", "expense", "Housing", 48.9))
    assert default_period(old, "Month", TODAY) == "Year"


def test_default_period_returns_preferred_when_nothing_matches():
    assert default_period(_ledger(("2025-03-01", "income", "Salary", 900.0)), "Month", TODAY) == "Month"
    assert default_period(pd.DataFrame(), "30days", TODAY) == "30days"


def test_overview_reports_fallback_only_when_period_changed():
    frame = _ledger(("2026-09-28", "expense", "Housing", 48.9))
    assert overview(frame, "Year", TODAY, 0.0, [], fallback_from="Month")["fallback_from"] == "Month"
    assert overview(frame, "Year", TODAY, 0.0, [], fallback_from="Year")["fallback_from"] is None
    assert overview(frame, "Year", TODAY, 0.0, [])["fallback_from"] is None


def test_overview_weekday_activity_and_trend():
    frame = _ledger(
        ("2026-12-02", "expense", "Food", 30.0),  # Wednesday
        ("2026-12-02", "income", "Salary", 100.0),  # Wednesday
        ("2026-12-04", "expense", "Travel", 10.0),  # Friday
        ("2026-07-15", "income", "Salary", 50.0),
    )
    data = overview(frame, "Month", TODAY, 0.0, [])
    wed = next(d for d in data["weekday"] if d["day"] == "Wed")
    fri = next(d for d in data["weekday"] if d["day"] == "Fri")
    assert (wed["count"], wed["spending"], fri["count"], fri["spending"]) == (2, 30.0, 1, 10.0)
    assert data["previous_rows"] == 0
    assert [m["month"] for m in data["trend"]] == ["2026-07-01", "2026-08-01", "2026-09-01", "2026-10-01", "2026-11-01", "2026-12-01"]
    assert data["trend"][-1]["savings_rate"] == 0.6 and data["trend"][1]["savings_rate"] is None


def test_month_insight_uses_current_month_when_it_has_spending():
    frame = _ledger(("2026-12-02", "expense", "Food", 30.0), ("2026-12-03", "expense", "Travel", 10.0))
    assert month_insight(frame, TODAY) == {"title": "This month", "text": "Food is your largest expense so far: $30 (75% of spending)."}


def test_month_insight_describes_latest_month_instead_of_saying_nothing():
    frame = _ledger(
        ("2026-08-10", "expense", "Food", 500.0),
        ("2026-09-05", "expense", "Housing", 90.0),
        ("2026-09-28", "expense", "Food", 10.0),
    )
    insight = month_insight(frame, TODAY)
    assert insight["title"] == "Latest month · Sep 2026"
    assert insight["text"] == "Housing was your largest expense: $90 (90% of spending)."
