"""
Transaction routes — CRUD + NLP auto-classification.

Endpoints:
  GET  /transactions          list with filters
  GET  /transactions/add      add form
  POST /transactions/add      save + auto-classify
  GET  /transactions/<id>     detail view
  POST /transactions/<id>/edit
  POST /transactions/<id>/delete
  POST /transactions/classify-ajax   (AJAX: classify before save)
"""

from datetime import date, datetime
from flask import (
    Blueprint, render_template, redirect, url_for,
    flash, request, jsonify
)
from flask_login import login_required, current_user
from flask_wtf import FlaskForm
from wtforms import (
    StringField, FloatField, DateField,
    SelectField, TextAreaField
)
from wtforms.validators import DataRequired, NumberRange, Optional

from app.extensions import db
from app.models.transaction import Transaction
from app.models.category import Category
from app.services.classifier_service import classify_transaction, get_category_obj

transactions_bp = Blueprint("transactions", __name__)


# ── Form ───────────────────────────────────────────────────────────────────────

class TransactionForm(FlaskForm):
    date        = DateField("Date", validators=[DataRequired()])
    amount      = FloatField("Amount (₹)", validators=[DataRequired(), NumberRange(min=0.01)])
    merchant    = StringField("Merchant / Payee", validators=[DataRequired()])
    description = TextAreaField("Description", validators=[Optional()])
    category_id = SelectField("Category", coerce=int, validators=[DataRequired()])
    payment_mode = SelectField("Payment Mode", choices=[
        ("UPI", "UPI"), ("Card", "Card"), ("Cash", "Cash"),
        ("Net Banking", "Net Banking"), ("Cheque", "Cheque"),
    ])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.category_id.choices = [
            (c.id, f"{c.icon}  {c.name}")
            for c in Category.query.order_by(Category.name).all()
        ]


# ── Helpers ────────────────────────────────────────────────────────────────────

def _month_spending(user_id: int, category_id: int = None) -> float:
    """Return total spending for the current month (optionally filtered by category)."""
    from sqlalchemy import func, extract
    today = date.today()
    q = db.session.query(func.sum(Transaction.amount)).filter(
        Transaction.user_id == user_id,
        extract("month", Transaction.date) == today.month,
        extract("year",  Transaction.date) == today.year,
    )
    if category_id:
        q = q.filter(Transaction.category_id == category_id)
    return float(q.scalar() or 0)


def _update_budget_spent(user_id: int, category_id: int):
    """Recalculate and update spent_amount on the relevant budget row."""
    from app.models.budget import Budget
    today = date.today()
    budget = Budget.query.filter_by(
        user_id=user_id, category_id=category_id,
        month=today.month, year=today.year
    ).first()
    if budget:
        budget.spent_amount = _month_spending(user_id, category_id)
        db.session.commit()


# ── Routes ─────────────────────────────────────────────────────────────────────

@transactions_bp.route("/transactions")
@login_required
def list_transactions():
    """Show all transactions with filters."""
    page     = request.args.get("page", 1, type=int)
    cat_id   = request.args.get("category", type=int)
    month    = request.args.get("month", type=int)
    year     = request.args.get("year", type=int, default=date.today().year)
    search   = request.args.get("q", "").strip()
    sort     = request.args.get("sort", "date_desc")

    q = Transaction.query.filter_by(user_id=current_user.id)

    if cat_id:
        q = q.filter(Transaction.category_id == cat_id)
    if month:
        from sqlalchemy import extract
        q = q.filter(
            extract("month", Transaction.date) == month,
            extract("year",  Transaction.date) == year,
        )
    if search:
        pattern = f"%{search}%"
        q = q.filter(
            db.or_(
                Transaction.merchant.ilike(pattern),
                Transaction.description.ilike(pattern),
            )
        )

    sort_map = {
        "date_desc":   Transaction.date.desc(),
        "date_asc":    Transaction.date.asc(),
        "amount_desc": Transaction.amount.desc(),
        "amount_asc":  Transaction.amount.asc(),
    }
    q = q.order_by(sort_map.get(sort, Transaction.date.desc()))

    pagination = q.paginate(page=page, per_page=20, error_out=False)
    categories = Category.query.order_by(Category.name).all()

    # Monthly summary
    from sqlalchemy import func, extract
    today = date.today()
    monthly_total = db.session.query(func.sum(Transaction.amount)).filter(
        Transaction.user_id == current_user.id,
        extract("month", Transaction.date) == today.month,
        extract("year",  Transaction.date) == today.year,
    ).scalar() or 0

    return render_template(
        "transactions/list.html",
        pagination=pagination,
        transactions=pagination.items,
        categories=categories,
        monthly_total=monthly_total,
        filters={"cat_id": cat_id, "month": month, "year": year, "q": search, "sort": sort},
    )


@transactions_bp.route("/transactions/add", methods=["GET", "POST"])
@login_required
def add_transaction():
    """Add a new transaction with NLP auto-classification."""
    form = TransactionForm()
    if form.data.get("date") is None:
        form.date.data = date.today()

    prediction = None

    if form.validate_on_submit():
        txn = Transaction(
            user_id=current_user.id,
            date=form.date.data,
            amount=form.amount.data,
            merchant=form.merchant.data.strip(),
            description=form.description.data or form.merchant.data,
            category_id=form.category_id.data,
            payment_mode=form.payment_mode.data,
            source="manual",
        )
        db.session.add(txn)
        db.session.commit()
        _update_budget_spent(current_user.id, txn.category_id)
        flash(f"Transaction of ₹{txn.amount:,.0f} added successfully.", "success")
        return redirect(url_for("transactions.list_transactions"))

    return render_template("transactions/add.html", form=form, prediction=prediction)


@transactions_bp.route("/transactions/<int:txn_id>")
@login_required
def detail(txn_id: int):
    """Transaction detail view."""
    txn = Transaction.query.filter_by(id=txn_id, user_id=current_user.id).first_or_404()
    return render_template("transactions/detail.html", txn=txn)


@transactions_bp.route("/transactions/<int:txn_id>/edit", methods=["GET", "POST"])
@login_required
def edit_transaction(txn_id: int):
    """Edit an existing transaction."""
    txn  = Transaction.query.filter_by(id=txn_id, user_id=current_user.id).first_or_404()
    form = TransactionForm(obj=txn)

    if form.validate_on_submit():
        old_cat_id        = txn.category_id
        txn.date          = form.date.data
        txn.amount        = form.amount.data
        txn.merchant      = form.merchant.data.strip()
        txn.description   = form.description.data or form.merchant.data
        txn.category_id   = form.category_id.data
        txn.payment_mode  = form.payment_mode.data
        db.session.commit()
        _update_budget_spent(current_user.id, old_cat_id)
        _update_budget_spent(current_user.id, txn.category_id)
        flash("Transaction updated.", "success")
        return redirect(url_for("transactions.list_transactions"))

    return render_template("transactions/add.html", form=form, txn=txn)


@transactions_bp.route("/transactions/<int:txn_id>/delete", methods=["POST"])
@login_required
def delete_transaction(txn_id: int):
    """Delete a transaction."""
    txn = Transaction.query.filter_by(id=txn_id, user_id=current_user.id).first_or_404()
    cat_id = txn.category_id
    db.session.delete(txn)
    db.session.commit()
    _update_budget_spent(current_user.id, cat_id)
    flash("Transaction deleted.", "info")
    return redirect(url_for("transactions.list_transactions"))


@transactions_bp.route("/transactions/classify-ajax", methods=["POST"])
@login_required
def classify_ajax():
    """
    AJAX endpoint — classify a transaction before saving.
    Returns JSON: {"category": "Food", "confidence": 0.91, "category_id": 3, "top3": [...]}
    """
    data       = request.get_json(force=True)
    desc       = data.get("description", "")
    merchant   = data.get("merchant", "")

    result = classify_transaction(desc, merchant)

    cat = get_category_obj(result["category"])
    result["category_id"] = cat.id if cat else None
    result["category_icon"] = cat.icon if cat else "📦"

    return jsonify(result)
