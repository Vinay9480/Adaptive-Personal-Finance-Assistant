"""
PDF Report Generator
Uses ReportLab to produce a professional monthly financial report PDF.

Entry point:
  generate_monthly_report(user, month, year) → file_path (str)
"""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

BASE_DIR     = Path(__file__).resolve().parent.parent.parent
REPORTS_DIR  = BASE_DIR / "instance" / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

MONTH_NAMES = ["", "January", "February", "March", "April", "May", "June",
               "July", "August", "September", "October", "November", "December"]

# Colour palette
PRIMARY  = (108/255, 99/255, 255/255)
SUCCESS  = (34/255,  197/255, 94/255)
DANGER   = (239/255, 68/255,  68/255)
WARNING  = (245/255, 158/255, 11/255)
NEUTRAL  = (71/255,  85/255,  105/255)
LIGHT    = (241/255, 245/255, 249/255)


def _inr(val: float) -> str:
    """Format as INR string."""
    s   = f"{abs(val):,.2f}"
    pfx = "-₹" if val < 0 else "₹"
    return pfx + s


def generate_monthly_report(user, month: int, year: int) -> str:
    """
    Generate a PDF monthly financial report for the user.
    Returns the absolute path to the saved PDF.
    """
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
        HRFlowable, KeepTogether,
    )
    from reportlab.lib.enums import TA_CENTER, TA_RIGHT, TA_LEFT

    from app.services.analytics_service import (
        get_monthly_kpis, get_category_breakdown,
        get_top_merchants, get_essential_breakdown,
    )
    from app.ml.behavior_model import compute_health_score
    from app.models.behavior import BehaviorProfile

    # ── Gather data ────────────────────────────────────────────
    kpis      = get_monthly_kpis(user.id, month, year, user.monthly_income or 0)
    cats      = get_category_breakdown(user.id, month, year)
    merchants = get_top_merchants(user.id, month, year, limit=5)
    essential = get_essential_breakdown(user.id, month, year)
    health    = compute_health_score(user.id, month, year, user.monthly_income or 0)
    profile   = BehaviorProfile.query.filter_by(user_id=user.id).first()

    # ── Output path ────────────────────────────────────────────
    filename   = f"report_{user.id}_{year}_{month:02d}.pdf"
    file_path  = REPORTS_DIR / filename

    # ── Document ───────────────────────────────────────────────
    doc  = SimpleDocTemplate(
        str(file_path), pagesize=A4,
        rightMargin=2*cm, leftMargin=2*cm,
        topMargin=2*cm,   bottomMargin=2*cm,
    )
    W    = A4[0] - 4*cm   # usable width
    rl_colors = colors

    # ── Styles ─────────────────────────────────────────────────
    styles = getSampleStyleSheet()
    h1  = ParagraphStyle("H1",  parent=styles["Heading1"],
                         fontSize=20, textColor=rl_colors.HexColor("#6C63FF"),
                         spaceAfter=4, fontName="Helvetica-Bold")
    h2  = ParagraphStyle("H2",  parent=styles["Heading2"],
                         fontSize=13, textColor=rl_colors.HexColor("#0F172A"),
                         spaceBefore=12, spaceAfter=4, fontName="Helvetica-Bold")
    body = ParagraphStyle("Body", parent=styles["Normal"],
                          fontSize=10, textColor=rl_colors.HexColor("#334155"),
                          spaceAfter=3)
    small = ParagraphStyle("Small", parent=styles["Normal"],
                           fontSize=8, textColor=rl_colors.HexColor("#64748B"))
    right = ParagraphStyle("Right", parent=body, alignment=TA_RIGHT)
    center = ParagraphStyle("Center", parent=body, alignment=TA_CENTER)

    story = []

    # ── Header ─────────────────────────────────────────────────
    story.append(Paragraph("FinanceIQ", h1))
    story.append(Paragraph(
        f"Monthly Financial Report — {MONTH_NAMES[month]} {year}",
        ParagraphStyle("Sub", parent=body, fontSize=12,
                       textColor=rl_colors.HexColor("#475569"))
    ))
    story.append(Paragraph(
        f"Prepared for: <b>{user.full_name or user.email}</b> &nbsp;|&nbsp; "
        f"Generated: {date.today().strftime('%d %B %Y')}",
        small
    ))
    story.append(HRFlowable(width=W, color=rl_colors.HexColor("#E2E8F0"),
                             thickness=1, spaceAfter=8))

    # ── KPI Summary ────────────────────────────────────────────
    story.append(Paragraph("Financial Summary", h2))

    kpi_data = [
        ["Metric", "Amount", "Notes"],
        ["Monthly Income",  _inr(kpis["income"]),
         f"{user.occupation or 'Salary'}"],
        ["Total Expenses",  _inr(kpis["expense"]),
         f"{kpis['txn_count']} transactions"],
        ["Savings",         _inr(kpis["savings"]),
         f"{kpis['savings_rate']}% savings rate"],
        ["Avg Transaction", _inr(kpis["avg_txn"]), "Per transaction"],
    ]

    kpi_style = TableStyle([
        ("BACKGROUND",   (0, 0), (-1, 0),  rl_colors.HexColor("#6C63FF")),
        ("TEXTCOLOR",    (0, 0), (-1, 0),  rl_colors.white),
        ("FONTNAME",     (0, 0), (-1, 0),  "Helvetica-Bold"),
        ("FONTSIZE",     (0, 0), (-1, 0),  10),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
         [rl_colors.HexColor("#F8FAFC"), rl_colors.white]),
        ("FONTSIZE",     (0, 1), (-1, -1), 10),
        ("TEXTCOLOR",    (0, 1), (-1, -1), rl_colors.HexColor("#334155")),
        ("FONTNAME",     (1, 1), (1, -1),  "Helvetica-Bold"),
        ("ALIGN",        (1, 0), (1, -1),  "RIGHT"),
        ("GRID",         (0, 0), (-1, -1), 0.3, rl_colors.HexColor("#E2E8F0")),
        ("ROWHEIGHT",    (0, 0), (-1, -1), 20),
        ("LEFTPADDING",  (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING",   (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 4),
    ])
    story.append(Table(kpi_data, colWidths=[W*0.4, W*0.3, W*0.3],
                        style=kpi_style))
    story.append(Spacer(1, 8))

    # ── Health Score ───────────────────────────────────────────
    story.append(Paragraph("Financial Health Score", h2))
    score_color = (
        "#22C55E" if health["score"] >= 70 else
        "#F59E0B" if health["score"] >= 50 else
        "#EF4444"
    )
    story.append(Paragraph(
        f'Health Score: <font color="{score_color}"><b>{health["score"]}/100 '
        f'(Grade: {health["grade"]})</b></font>', body
    ))
    story.append(Paragraph(f"💡 {health['tip']}", small))
    story.append(Spacer(1, 6))

    # Component table
    comp_data = [["Component", "Score", "Weight"]]
    comp_meta = [
        ("Savings Rate",    "savings_rate",    "30%"),
        ("Expense Control", "expense_ratio",   "25%"),
        ("Essential Spend", "essential_ratio", "15%"),
        ("Budget Adherence","budget_adherence","15%"),
        ("Diversity",       "txn_diversity",   "10%"),
        ("No Anomalies",    "no_anomalies",    "5%"),
    ]
    for label, key, weight in comp_meta:
        val = health["components"].get(key, 0)
        comp_data.append([label, f"{val:.0f}/100", weight])

    story.append(Table(comp_data, colWidths=[W*0.5, W*0.25, W*0.25],
                        style=kpi_style))
    story.append(Spacer(1, 8))

    # ── Category Breakdown ─────────────────────────────────────
    if cats["categories"]:
        story.append(Paragraph("Spending by Category", h2))
        cat_data = [["Category", "Amount", "% of Total", "Transactions"]]
        for c in cats["categories"]:
            cat_data.append([
                f"{c['icon']} {c['name']}",
                _inr(c["amount"]),
                f"{c['pct']}%",
                str(c["count"]),
            ])
        story.append(Table(cat_data, colWidths=[W*0.35, W*0.25, W*0.2, W*0.2],
                            style=kpi_style))
        story.append(Spacer(1, 8))

    # ── Essential vs Non-Essential ────────────────────────────
    story.append(Paragraph("Spending Classification", h2))
    ess_data = [
        ["Type",           "Amount",                   "Percentage"],
        ["Essential",      _inr(essential["essential"]),
         f"{essential['essential_pct']}%"],
        ["Non-Essential",  _inr(essential["non_essential"]),
         f"{essential['non_essential_pct']}%"],
    ]
    story.append(Table(ess_data, colWidths=[W*0.4, W*0.3, W*0.3],
                        style=kpi_style))
    story.append(Spacer(1, 8))

    # ── Top Merchants ──────────────────────────────────────────
    if merchants:
        story.append(Paragraph("Top Merchants", h2))
        merch_data = [["#", "Merchant", "Total Spent", "Transactions"]]
        for i, m in enumerate(merchants, 1):
            merch_data.append([
                str(i), m["merchant"], _inr(m["total"]), str(m["count"])
            ])
        story.append(Table(merch_data, colWidths=[W*0.1, W*0.4, W*0.3, W*0.2],
                            style=kpi_style))
        story.append(Spacer(1, 8))

    # ── Personality ────────────────────────────────────────────
    if profile:
        story.append(Paragraph("Spending Personality", h2))
        meta = profile.meta
        story.append(Paragraph(
            f"{meta['icon']} <b>{profile.personality_type}</b> — {meta['description']}",
            body
        ))
        story.append(Spacer(1, 4))

    # ── Footer ─────────────────────────────────────────────────
    story.append(HRFlowable(width=W, color=rl_colors.HexColor("#E2E8F0"),
                             thickness=1, spaceBefore=12))
    story.append(Paragraph(
        f"Generated by FinanceIQ · KLE Institute of Technology Gokul, Hubli · "
        f"{date.today().strftime('%d %b %Y')}",
        small
    ))

    doc.build(story)

    # Save record to DB
    _save_report_record(user.id, month, year, kpis, str(file_path))
    return str(file_path)


def _save_report_record(user_id, month, year, kpis, pdf_path):
    from app.models.report import MonthlyReport
    from app.extensions import db
    existing = MonthlyReport.query.filter_by(
        user_id=user_id, month=month, year=year
    ).first()
    if existing:
        existing.pdf_path = pdf_path
    else:
        db.session.add(MonthlyReport(
            user_id=user_id, month=month, year=year,
            total_income=kpis["income"],
            total_expense=kpis["expense"],
            savings=kpis["savings"],
            savings_rate=kpis["savings_rate"],
            pdf_path=pdf_path,
        ))
    db.session.commit()
