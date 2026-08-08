"""Dashboard route — main analytics hub."""

import json
from datetime import date
from flask import Blueprint, render_template, request
from flask_login import login_required, current_user

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/")
@dashboard_bp.route("/dashboard")
@login_required
def index():
    """Render the main analytics dashboard with real chart data."""
    today = date.today()
    month = request.args.get("month", today.month, type=int)
    year  = request.args.get("year",  today.year,  type=int)

    from app.services.analytics_service import get_dashboard_data
    data = get_dashboard_data(
        user_id=current_user.id,
        month=month,
        year=year,
        monthly_income=current_user.monthly_income or 0,
    )

    # Serialise chart data to JSON for Jinja → JS
    chart_json = json.dumps({
        "categories": data["categories"],
        "trend":      data["trend"],
        "daily":      data["daily"],
        "weekday":    data["weekday"],
        "payment":    data["payment"],
    })

    # Month navigation helpers
    prev_month = month - 1 if month > 1 else 12
    prev_year  = year if month > 1 else year - 1
    next_month = month + 1 if month < 12 else 1
    next_year  = year if month < 12 else year + 1
    is_current = (month == today.month and year == today.year)

    MONTH_NAMES = ["", "January", "February", "March", "April", "May", "June",
                   "July", "August", "September", "October", "November", "December"]

    from datetime import datetime as _dt
    now_hour = _dt.now().hour
    greeting = "morning" if now_hour < 12 else ("afternoon" if now_hour < 17 else "evening")

    return render_template(
        "dashboard/index.html",
        data=data,
        chart_json=chart_json,
        month=month,
        year=year,
        month_name=MONTH_NAMES[month],
        prev_month=prev_month, prev_year=prev_year,
        next_month=next_month, next_year=next_year,
        is_current=is_current,
        today=today,
        greeting=greeting,
    )

