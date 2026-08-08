"""
Expense Forecaster
Algorithm: Linear Regression (trend extrapolation) + 3-month rolling average

Predicts:
  - Next month total expense
  - Next 3-month expense trajectory
  - Per-category 30-day forecast
  - Savings projection

Entry points:
  forecast_next_month(user_id, monthly_income) → dict
  forecast_trajectory(user_id, n_months)       → dict
  forecast_by_category(user_id)                → dict
"""

from __future__ import annotations

import numpy as np
from datetime import date, timedelta
from typing import Optional


MONTH_NAMES = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
               "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _get_monthly_totals(user_id: int, n_months: int = 6) -> list[tuple[int, int, float]]:
    """
    Return list of (month, year, total_expense) for the last n_months.
    Months with no data get 0.0.
    """
    from sqlalchemy import func, extract
    from app.extensions import db
    from app.models.transaction import Transaction

    today  = date.today()
    result = []

    for offset in range(n_months - 1, -1, -1):
        m = today.month - offset
        y = today.year
        while m <= 0:
            m += 12
            y -= 1
        total = (
            db.session.query(func.sum(Transaction.amount))
            .filter(
                Transaction.user_id == user_id,
                extract("month", Transaction.date) == m,
                extract("year",  Transaction.date) == y,
            )
            .scalar() or 0.0
        )
        result.append((m, y, float(total)))

    return result


def _linear_trend(values: list[float]) -> tuple[float, float]:
    """
    Fit y = mx + b to values.
    Returns (slope m, intercept b).
    """
    n = len(values)
    if n < 2:
        return 0.0, values[0] if values else 0.0
    x    = np.arange(n, dtype=float)
    y    = np.array(values, dtype=float)
    xm   = x.mean()
    ym   = y.mean()
    denom = ((x - xm) ** 2).sum()
    if denom == 0:
        return 0.0, ym
    m = ((x - xm) * (y - ym)).sum() / denom
    b = ym - m * xm
    return float(m), float(b)


def forecast_next_month(user_id: int, monthly_income: float = 0) -> dict:
    """
    Forecast next month's total expense using linear regression + 3-month rolling average.
    Returns a bundle suitable for the forecast page.
    """
    history = _get_monthly_totals(user_id, n_months=6)
    values  = [h[2] for h in history]
    non_zero = [v for v in values if v > 0]

    if not non_zero:
        return _empty_forecast()

    # Method 1: Linear regression
    slope, intercept = _linear_trend(values)
    lr_forecast      = max(0, intercept + slope * len(values))

    # Method 2: 3-month rolling average
    last3        = [v for v in values[-3:] if v > 0]
    rolling_avg  = sum(last3) / len(last3) if last3 else lr_forecast

    # Ensemble: weighted average (60% rolling, 40% LR)
    ensemble = round(0.60 * rolling_avg + 0.40 * lr_forecast, 2)

    # Confidence interval (±1 std of last 3 months)
    std_dev   = float(np.std(last3)) if len(last3) > 1 else ensemble * 0.10
    lower     = max(0, round(ensemble - std_dev, 2))
    upper     = round(ensemble + std_dev, 2)

    # Savings projection
    income        = monthly_income if monthly_income > 0 else ensemble * 1.5
    proj_savings  = max(0, round(income - ensemble, 2))
    proj_sav_rate = round(proj_savings / income * 100, 1) if income else 0

    today      = date.today()
    next_month = today.month + 1 if today.month < 12 else 1
    next_year  = today.year if today.month < 12 else today.year + 1

    return {
        "forecast":        ensemble,
        "lr_forecast":     round(lr_forecast, 2),
        "rolling_avg":     round(rolling_avg, 2),
        "lower_bound":     lower,
        "upper_bound":     upper,
        "slope":           round(slope, 2),
        "trend":           "up" if slope > 50 else ("down" if slope < -50 else "stable"),
        "proj_savings":    proj_savings,
        "proj_sav_rate":   proj_sav_rate,
        "income":          income,
        "next_month_name": MONTH_NAMES[next_month],
        "next_year":       next_year,
        "history":         [
            {
                "month_label": f"{MONTH_NAMES[h[0]]} {str(h[1])[-2:]}",
                "actual":      round(h[2], 2),
            }
            for h in history
        ],
        "has_data": bool(non_zero),
    }


def forecast_trajectory(user_id: int, n_months: int = 3,
                        monthly_income: float = 0) -> dict:
    """
    Forecast expense for the next n_months using linear regression.
    Returns chart data for the forecast page.
    """
    history = _get_monthly_totals(user_id, n_months=6)
    values  = [h[2] for h in history]
    non_zero = [v for v in values if v > 0]

    if not non_zero:
        return {"labels": [], "actuals": [], "forecasts": [], "savings": []}

    slope, intercept = _linear_trend(values)
    income = monthly_income if monthly_income > 0 else max(non_zero) * 1.5

    today   = date.today()
    labels  = [f"{MONTH_NAMES[h[0]]} {str(h[1])[-2:]}" for h in history]
    actuals = [round(h[2], 2) for h in history]

    # Project forward
    future_labels    = []
    future_forecasts = []
    future_savings   = []

    for i in range(1, n_months + 1):
        m = today.month + i
        y = today.year
        while m > 12:
            m -= 12
            y += 1
        val = max(0, round(intercept + slope * (len(values) + i - 1), 2))
        future_labels.append(f"{MONTH_NAMES[m]} {str(y)[-2:]}")
        future_forecasts.append(val)
        future_savings.append(max(0, round(income - val, 2)))

    return {
        "labels":           labels + future_labels,
        "actuals":          actuals + [None] * n_months,
        "forecasts":        [None] * len(history) + future_forecasts,
        "savings":          [max(0, round(income - a, 2)) for a in actuals] + future_savings,
        "future_labels":    future_labels,
        "future_forecasts": future_forecasts,
        "trend_direction":  "up" if slope > 50 else ("down" if slope < -50 else "stable"),
    }


def forecast_by_category(user_id: int, monthly_income: float = 0) -> list[dict]:
    """
    Forecast next month's spending per category based on 3-month average.
    """
    from sqlalchemy import func, extract
    from app.extensions import db
    from app.models.transaction import Transaction
    from app.models.category import Category

    today  = date.today()
    result = []

    cats = Category.query.all()
    for cat in cats:
        monthly_vals = []
        for offset in range(3):
            m = today.month - offset
            y = today.year
            while m <= 0:
                m += 12
                y -= 1
            total = (
                db.session.query(func.sum(Transaction.amount))
                .filter(
                    Transaction.user_id == user_id,
                    Transaction.category_id == cat.id,
                    extract("month", Transaction.date) == m,
                    extract("year",  Transaction.date) == y,
                )
                .scalar() or 0.0
            )
            monthly_vals.append(float(total))

        non_zero = [v for v in monthly_vals if v > 0]
        if not non_zero:
            continue

        avg_spend = sum(non_zero) / len(non_zero)
        slope, _  = _linear_trend(monthly_vals)
        forecast  = max(0, round(avg_spend + slope, 2))

        result.append({
            "category": cat.name,
            "icon":     cat.icon,
            "color":    cat.color,
            "avg_3m":   round(avg_spend, 2),
            "forecast": forecast,
            "trend":    "up" if slope > 20 else ("down" if slope < -20 else "stable"),
        })

    return sorted(result, key=lambda x: -x["forecast"])


def _empty_forecast() -> dict:
    return {
        "forecast": 0, "lr_forecast": 0, "rolling_avg": 0,
        "lower_bound": 0, "upper_bound": 0, "slope": 0,
        "trend": "stable", "proj_savings": 0, "proj_sav_rate": 0,
        "income": 0, "next_month_name": "", "next_year": date.today().year,
        "history": [], "has_data": False,
    }
