"""Reports routes — generate and download PDF monthly reports."""

from datetime import date
from flask import Blueprint, send_file, flash, redirect, url_for, render_template, abort
from flask_login import login_required, current_user

reports_bp = Blueprint("reports", __name__)


@reports_bp.route("/reports")
@login_required
def index():
    from app.models.report import MonthlyReport
    reports = (
        MonthlyReport.query
        .filter_by(user_id=current_user.id)
        .order_by(MonthlyReport.year.desc(), MonthlyReport.month.desc())
        .all()
    )
    today = date.today()
    return render_template("reports/index.html", reports=reports, today=today)


@reports_bp.route("/reports/generate/<int:month>/<int:year>")
@login_required
def generate(month: int, year: int):
    """Generate a PDF report for the given month/year and download it."""
    if not (1 <= month <= 12 and 2020 <= year <= 2030):
        abort(400)
    try:
        from app.services.report_service import generate_monthly_report
        pdf_path = generate_monthly_report(current_user, month, year)
        from pathlib import Path
        month_names = ["","Jan","Feb","Mar","Apr","May","Jun",
                       "Jul","Aug","Sep","Oct","Nov","Dec"]
        return send_file(
            pdf_path,
            as_attachment=True,
            download_name=f"FinanceIQ_Report_{month_names[month]}_{year}.pdf",
            mimetype="application/pdf",
        )
    except Exception as e:
        flash(f"Report generation failed: {e}", "danger")
        return redirect(url_for("reports.index"))


@reports_bp.route("/reports/generate/current")
@login_required
def generate_current():
    today = date.today()
    return redirect(url_for("reports.generate", month=today.month, year=today.year))
