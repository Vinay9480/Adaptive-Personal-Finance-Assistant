"""
Analytics Service
Computes all KPI values and chart datasets for the dashboard.

Functions:
  get_monthly_kpis(user_id, month, year)   → income, expense, savings, rate
  get_category_breakdown(user_id, ...)     → pie chart data
  get_monthly_trend(user_id, n_months)     → line chart data
  get_daily_spending(user_id, month, year) → bar chart data
  get_top_merchants(user_id, ...)          → ranked merchants
  get_weekly_heatmap(user_id, ...)         → day-of-week × hour heatmap
  get_dashboard_data(user_id, month, year) → all of the above bundled
"""

from __future__ import annotations

from datetime import date, timedelta
from collections import defaultdict
from typing import Optional

from sqlalchemy import func, extract
from app.extensions import db
from app.models.transaction import Transaction
from app.models.category import Category
from app.models.budget import Budget


# ── Helpers ────────────────────────────────────────────────────────────────────

def _txn_query(user_id: int, month: int, year: int):
    """Base query filtered to a specific user / month / year."""
    return (
        Transaction.query
        .filter_by(user_id=user_id)
        .filter(
            extract("month", Transaction.date) == month,
            extract("year",  Transaction.date) == year,
        )
    )


def _format_inr(value: float) -> str:
    """Format a number as Indian Rupee string for display."""
    if value >= 1_00_000:
        return f"₹{value/1_00_000:.1f}L"
    if value >= 1_000:
        return f"₹{value/1_000:.1f}K"
    return f"₹{value:.0f}"


MONTH_NAMES = [
    "", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
]

DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


# ── KPI Summary ────────────────────────────────────────────────────────────────

def get_monthly_kpis(user_id: int, month: int, year: int,
                     monthly_income: float = 0) -> dict:
    """
    Return the four headline KPIs for the dashboard cards.
    """
    total_expense = (
        db.session.query(func.sum(Transaction.amount))
        .filter(
            Transaction.user_id == user_id,
            extract("month", Transaction.date) == month,
            extract("year",  Transaction.date) == year,
        )
        .scalar() or 0.0
    )

    # Previous month for delta
    prev_month = month - 1 if month > 1 else 12
    prev_year  = year if month > 1 else year - 1
    prev_expense = (
        db.session.query(func.sum(Transaction.amount))
        .filter(
            Transaction.user_id == user_id,
            extract("month", Transaction.date) == prev_month,
            extract("year",  Transaction.date) == prev_year,
        )
        .scalar() or 0.0
    )

    savings      = max(monthly_income - total_expense, 0)
    savings_rate = (savings / monthly_income * 100) if monthly_income else 0
    expense_delta = (
        ((total_expense - prev_expense) / prev_expense * 100) if prev_expense else 0
    )

    txn_count = _txn_query(user_id, month, year).count()

    return {
        "income":        round(monthly_income, 2),
        "expense":       round(total_expense, 2),
        "savings":       round(savings, 2),
        "savings_rate":  round(savings_rate, 1),
        "expense_delta": round(expense_delta, 1),
        "txn_count":     txn_count,
        "avg_txn":       round(total_expense / txn_count, 2) if txn_count else 0,
        "month_label":   f"{MONTH_NAMES[month]} {year}",
    }


# ── Category Breakdown ─────────────────────────────────────────────────────────

def get_category_breakdown(user_id: int, month: int, year: int) -> dict:
    """
    Return category-wise spending for the donut/pie chart.
    """
    rows = (
        db.session.query(
            Category.name,
            Category.color,
            Category.icon,
            func.sum(Transaction.amount).label("total"),
            func.count(Transaction.id).label("count"),
        )
        .join(Transaction, Transaction.category_id == Category.id)
        .filter(
            Transaction.user_id == user_id,
            extract("month", Transaction.date) == month,
            extract("year",  Transaction.date) == year,
        )
        .group_by(Category.id)
        .order_by(func.sum(Transaction.amount).desc())
        .all()
    )

    total = sum(r.total for r in rows)
    categories = [
        {
            "name":    r.name,
            "color":   r.color,
            "icon":    r.icon,
            "amount":  round(r.total, 2),
            "count":   r.count,
            "pct":     round(r.total / total * 100, 1) if total else 0,
            "label":   _format_inr(r.total),
        }
        for r in rows
    ]

    return {
        "categories": categories,
        "total":      round(total, 2),
        "labels":     [c["name"]  for c in categories],
        "values":     [c["amount"] for c in categories],
        "colors":     [c["color"]  for c in categories],
    }


# ── Monthly Trend ──────────────────────────────────────────────────────────────

def get_monthly_trend(user_id: int, n_months: int = 6) -> dict:
    """
    Return month-by-month spending totals for the last n_months.
    Used for the line/area chart.
    """
    today  = date.today()
    months = []
    for offset in range(n_months - 1, -1, -1):
        m = today.month - offset
        y = today.year
        while m <= 0:
            m += 12
            y -= 1
        months.append((m, y))

    labels   = []
    expenses = []
    for m, y in months:
        total = (
            db.session.query(func.sum(Transaction.amount))
            .filter(
                Transaction.user_id == user_id,
                extract("month", Transaction.date) == m,
                extract("year",  Transaction.date) == y,
            )
            .scalar() or 0.0
        )
        labels.append(f"{MONTH_NAMES[m]} {str(y)[-2:]}")
        expenses.append(round(total, 2))

    return {"labels": labels, "expenses": expenses}


# ── Daily Spending (Bar Chart) ─────────────────────────────────────────────────

def get_daily_spending(user_id: int, month: int, year: int) -> dict:
    """
    Return day-by-day spending for the current month.
    """
    import calendar
    days_in_month = calendar.monthrange(year, month)[1]

    # Aggregate by day
    rows = (
        db.session.query(
            extract("day", Transaction.date).label("day"),
            func.sum(Transaction.amount).label("total"),
        )
        .filter(
            Transaction.user_id == user_id,
            extract("month", Transaction.date) == month,
            extract("year",  Transaction.date) == year,
        )
        .group_by(extract("day", Transaction.date))
        .all()
    )

    day_map = {int(r.day): round(r.total, 2) for r in rows}
    labels  = list(range(1, days_in_month + 1))
    values  = [day_map.get(d, 0) for d in labels]

    return {"labels": labels, "values": values}


# ── Top Merchants ──────────────────────────────────────────────────────────────

def get_top_merchants(user_id: int, month: int, year: int, limit: int = 8) -> list[dict]:
    """
    Return the top merchants by total spend this month.
    """
    rows = (
        db.session.query(
            Transaction.merchant,
            func.sum(Transaction.amount).label("total"),
            func.count(Transaction.id).label("count"),
        )
        .filter(
            Transaction.user_id == user_id,
            extract("month", Transaction.date) == month,
            extract("year",  Transaction.date) == year,
            Transaction.merchant.isnot(None),
        )
        .group_by(Transaction.merchant)
        .order_by(func.sum(Transaction.amount).desc())
        .limit(limit)
        .all()
    )

    return [
        {
            "merchant": r.merchant,
            "total":    round(r.total, 2),
            "count":    r.count,
            "label":    _format_inr(r.total),
        }
        for r in rows
    ]


# ── Day-of-Week Spending Pattern ───────────────────────────────────────────────

def get_weekday_pattern(user_id: int, month: int, year: int) -> dict:
    """
    Return average spending per day-of-week (Mon–Sun).
    """
    rows = _txn_query(user_id, month, year).all()

    day_totals: dict[int, float] = defaultdict(float)
    day_counts: dict[int, int]   = defaultdict(int)

    for txn in rows:
        dow = txn.date.weekday()   # 0=Mon … 6=Sun
        day_totals[dow] += txn.amount
        day_counts[dow]  += 1

    averages = [
        round(day_totals[d] / day_counts[d], 2) if day_counts[d] else 0
        for d in range(7)
    ]

    return {
        "labels":   DAY_NAMES,
        "averages": averages,
        "highest":  DAY_NAMES[averages.index(max(averages))] if any(averages) else "—",
    }


# ── Payment Mode Breakdown ────────────────────────────────────────────────────

def get_payment_mode_breakdown(user_id: int, month: int, year: int) -> dict:
    """Return spending split by payment mode (UPI / Card / Cash / etc.)."""
    rows = (
        db.session.query(
            Transaction.payment_mode,
            func.sum(Transaction.amount).label("total"),
            func.count(Transaction.id).label("count"),
        )
        .filter(
            Transaction.user_id == user_id,
            extract("month", Transaction.date) == month,
            extract("year",  Transaction.date) == year,
        )
        .group_by(Transaction.payment_mode)
        .order_by(func.sum(Transaction.amount).desc())
        .all()
    )

    total = sum(r.total for r in rows)
    return {
        "labels": [r.payment_mode or "Unknown" for r in rows],
        "values": [round(r.total, 2)            for r in rows],
        "counts": [r.count                      for r in rows],
        "pcts":   [round(r.total / total * 100, 1) if total else 0 for r in rows],
    }


# ── Essential vs Non-Essential ────────────────────────────────────────────────

def get_essential_breakdown(user_id: int, month: int, year: int) -> dict:
    """Return essential vs non-essential spending split."""
    rows = (
        db.session.query(
            Category.is_essential,
            func.sum(Transaction.amount).label("total"),
        )
        .join(Transaction, Transaction.category_id == Category.id)
        .filter(
            Transaction.user_id == user_id,
            extract("month", Transaction.date) == month,
            extract("year",  Transaction.date) == year,
        )
        .group_by(Category.is_essential)
        .all()
    )

    essential     = 0.0
    non_essential = 0.0
    for r in rows:
        if r.is_essential:
            essential = r.total
        else:
            non_essential = r.total

    total = essential + non_essential
    return {
        "essential":         round(essential, 2),
        "non_essential":     round(non_essential, 2),
        "essential_pct":     round(essential / total * 100, 1) if total else 0,
        "non_essential_pct": round(non_essential / total * 100, 1) if total else 0,
    }


# ── Budget Utilisation ────────────────────────────────────────────────────────

def get_budget_status(user_id: int, month: int, year: int) -> list[dict]:
    """Return list of budgets with utilisation % for the progress bars."""
    budgets = (
        Budget.query
        .filter_by(user_id=user_id, month=month, year=year)
        .order_by(Budget.spent_amount.desc())
        .all()
    )

    result = []
    for b in budgets:
        cat = db.session.get(Category, b.category_id)
        result.append({
            "category":      cat.name  if cat else "Unknown",
            "icon":          cat.icon  if cat else "📦",
            "color":         cat.color if cat else "#6B7280",
            "budgeted":      b.budgeted_amount,
            "spent":         b.spent_amount,
            "remaining":     b.remaining,
            "utilisation":   b.utilization_pct,
            "over_budget":   b.spent_amount > b.budgeted_amount,
        })
    return result


# ── Bundle ────────────────────────────────────────────────────────────────────

def get_dashboard_data(user_id: int, month: int, year: int,
                       monthly_income: float = 0) -> dict:
    """
    Return all dashboard data in a single call to minimise DB round-trips.
    """
    return {
        "kpis":        get_monthly_kpis(user_id, month, year, monthly_income),
        "categories":  get_category_breakdown(user_id, month, year),
        "trend":       get_monthly_trend(user_id, n_months=6),
        "daily":       get_daily_spending(user_id, month, year),
        "merchants":   get_top_merchants(user_id, month, year),
        "weekday":     get_weekday_pattern(user_id, month, year),
        "payment":     get_payment_mode_breakdown(user_id, month, year),
        "essential":   get_essential_breakdown(user_id, month, year),
        "budget":      get_budget_status(user_id, month, year),
    }
