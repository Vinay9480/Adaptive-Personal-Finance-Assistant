"""Budget management routes — set/edit/reset monthly category budgets."""

from datetime import date
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from app.extensions import db

budget_bp = Blueprint("budget", __name__)


@budget_bp.route("/budget")
@login_required
def index():
    from app.models.budget import Budget
    from app.models.category import Category
    from app.services.analytics_service import get_monthly_kpis

    today = date.today()
    m, y  = today.month, today.year

    categories = Category.query.order_by(Category.name).all()
    budgets    = {
        b.category_id: b
        for b in Budget.query.filter_by(user_id=current_user.id, month=m, year=y).all()
    }
    kpis = get_monthly_kpis(current_user.id, m, y, current_user.monthly_income or 0)

    total_budgeted = sum(b.budgeted_amount for b in budgets.values())
    total_spent    = sum(b.spent_amount    for b in budgets.values())

    return render_template("budget/index.html",
                           categories=categories, budgets=budgets,
                           kpis=kpis, month=m, year=y,
                           total_budgeted=total_budgeted, total_spent=total_spent)


@budget_bp.route("/budget/save", methods=["POST"])
@login_required
def save():
    """Save budget amounts for all categories for this month."""
    from app.models.budget import Budget
    from app.models.category import Category

    today = date.today()
    m, y  = today.month, today.year
    cats  = Category.query.all()
    saved = 0

    for cat in cats:
        key    = f"budget_{cat.id}"
        amount = request.form.get(key, "").strip()
        if not amount:
            continue
        try:
            amount = float(amount)
        except ValueError:
            continue
        if amount < 0:
            continue

        b = Budget.query.filter_by(
            user_id=current_user.id, category_id=cat.id, month=m, year=y
        ).first()

        if b:
            b.budgeted_amount = amount
        else:
            b = Budget(
                user_id=current_user.id,
                category_id=cat.id,
                month=m, year=y,
                budgeted_amount=amount,
                spent_amount=0.0,
            )
            db.session.add(b)

        # Sync spent amount from current transactions
        from sqlalchemy import func, extract
        from app.models.transaction import Transaction
        spent = db.session.query(func.sum(Transaction.amount)).filter(
            Transaction.user_id == current_user.id,
            Transaction.category_id == cat.id,
            extract("month", Transaction.date) == m,
            extract("year",  Transaction.date) == y,
        ).scalar() or 0.0
        b.spent_amount = float(spent)
        saved += 1

    db.session.commit()
    flash(f"Budgets saved for {date(y, m, 1).strftime('%B %Y')} ({saved} categories).", "success")
    return redirect(url_for("budget.index"))


@budget_bp.route("/budget/suggest")
@login_required
def suggest():
    """Return AI-suggested budgets based on spending personality."""
    from app.models.behavior import BehaviorProfile

    income  = current_user.monthly_income or 50000
    profile = BehaviorProfile.query.filter_by(user_id=current_user.id).first()
    ptype   = profile.personality_type if profile else "Balanced"

    # Use the personality weights from the seed service
    weights = {
        "Balanced":  {"Food":0.20,"Groceries":0.12,"Transport":0.10,"Bills":0.15,
                      "Shopping":0.10,"Entertainment":0.08,"Healthcare":0.05,
                      "Education":0.08,"Travel":0.07,"Others":0.05},
        "Impulsive": {"Food":0.25,"Groceries":0.08,"Transport":0.10,"Bills":0.10,
                      "Shopping":0.15,"Entertainment":0.12,"Healthcare":0.05,
                      "Education":0.05,"Travel":0.05,"Others":0.05},
        "Saver":     {"Food":0.15,"Groceries":0.18,"Transport":0.08,"Bills":0.18,
                      "Shopping":0.05,"Entertainment":0.05,"Healthcare":0.10,
                      "Education":0.12,"Travel":0.04,"Others":0.05},
        "Luxury":    {"Food":0.18,"Groceries":0.06,"Transport":0.10,"Bills":0.08,
                      "Shopping":0.22,"Entertainment":0.12,"Healthcare":0.06,
                      "Education":0.06,"Travel":0.08,"Others":0.04},
    }
    profile_weights = weights.get(ptype, weights["Balanced"])
    expense_ratios  = {"Balanced":0.70,"Impulsive":0.80,"Saver":0.50,"Luxury":0.85}
    expense_budget  = income * expense_ratios.get(ptype, 0.70)

    suggestions = {
        cat: round(expense_budget * w, 2)
        for cat, w in profile_weights.items()
    }
    return jsonify({"suggestions": suggestions, "personality": ptype})
