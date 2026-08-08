"""
SMS Import routes — paste bank SMS → parse → preview → save to DB.

Endpoints:
  GET  /sms                  import landing page
  POST /sms/parse            parse submitted SMS, return preview
  POST /sms/save             save confirmed parsed transactions
  GET  /sms/history          past SMS parse logs
"""

import json
from datetime import date
from typing import Optional
from flask import (
    Blueprint, render_template, redirect, url_for,
    flash, request, jsonify, session
)
from flask_login import login_required, current_user
from flask_wtf import FlaskForm
from wtforms import TextAreaField
from wtforms.validators import DataRequired

from app.extensions import db
from app.ml.sms_parser import parse_bulk, split_sms_text, SMSParseResult
from app.models.transaction import Transaction
from app.models.report import SMSParseLog
from app.services.classifier_service import classify_transaction, get_category_obj

sms_bp = Blueprint("sms", __name__)


class SMSImportForm(FlaskForm):
    sms_text = TextAreaField(
        "Paste SMS Messages",
        validators=[DataRequired(message="Please paste at least one SMS message.")],
    )


# ── Routes ─────────────────────────────────────────────────────────────────────

@sms_bp.route("/sms")
@login_required
def index():
    """SMS import landing page with examples."""
    form = SMSImportForm()
    stats = _get_parse_stats()
    return render_template("sms/index.html", form=form, stats=stats)


@sms_bp.route("/sms/parse", methods=["POST"])
@login_required
def parse():
    """Parse submitted SMS text and show preview table."""
    form = SMSImportForm()
    if not form.validate_on_submit():
        flash("Please paste at least one SMS message.", "warning")
        return redirect(url_for("sms.index"))

    raw_text = form.sms_text.data.strip()
    sms_list = split_sms_text(raw_text)
    bulk     = parse_bulk(sms_list)

    # Auto-classify each successfully parsed SMS
    previews = []
    for result in bulk.results:
        if result.status != "success":
            previews.append({"result": result, "category": None, "category_id": None})
            continue

        classification = classify_transaction(
            result.merchant or "",
            result.merchant or "",
        )
        cat = get_category_obj(classification["category"])
        previews.append({
            "result":      result,
            "category":    classification["category"],
            "category_id": cat.id if cat else None,
            "confidence":  classification["confidence"],
            "clf_source":  classification.get("source", "ml"),
        })

    # Stash previews in session for /sms/save
    session["sms_previews"] = json.dumps([
        {
            **p["result"].to_dict(),
            "raw_sms":     p["result"].raw_sms,
            "category":    p["category"],
            "category_id": p["category_id"],
        }
        for p in previews
    ], default=str)

    from app.models.category import Category
    categories = Category.query.order_by(Category.name).all()

    return render_template(
        "sms/preview.html",
        previews=previews,
        bulk=bulk,
        categories=categories,
    )


@sms_bp.route("/sms/save", methods=["POST"])
@login_required
def save():
    """Save user-confirmed parsed transactions to DB."""
    raw_previews = session.get("sms_previews")
    if not raw_previews:
        flash("Session expired. Please re-paste your SMS messages.", "warning")
        return redirect(url_for("sms.index"))

    previews = json.loads(raw_previews)

    # Get user-edited category selections from form
    saved_count  = 0
    skipped_count = 0

    for idx, preview in enumerate(previews):
        if preview.get("status") != "success":
            skipped_count += 1
            _log_sms(preview, transaction_id=None)
            continue

        # Check if this row was unchecked by user
        checkbox_key = f"include_{idx}"
        if not request.form.get(checkbox_key):
            skipped_count += 1
            continue

        category_id = int(request.form.get(f"category_{idx}", 0) or 0) or preview.get("category_id")

        txn_date = date.fromisoformat(preview["txn_date"]) if preview.get("txn_date") else date.today()

        txn = Transaction(
            user_id=current_user.id,
            date=txn_date,
            amount=preview["amount"],
            merchant=preview["merchant"],
            description=f"SMS import: {preview['merchant']}",
            category_id=category_id,
            payment_mode="UPI",
            source="sms",
        )
        db.session.add(txn)
        db.session.flush()
        _log_sms(preview, transaction_id=txn.id)
        saved_count += 1

    db.session.commit()
    session.pop("sms_previews", None)

    flash(
        f"✅ {saved_count} transaction{'s' if saved_count != 1 else ''} imported from SMS. "
        f"{skipped_count} skipped.",
        "success",
    )
    return redirect(url_for("transactions.list_transactions"))


@sms_bp.route("/sms/history")
@login_required
def history():
    """Show last 50 SMS parse log entries for this user."""
    logs = (
        SMSParseLog.query
        .filter_by(user_id=current_user.id)
        .order_by(SMSParseLog.parsed_at.desc())
        .limit(50)
        .all()
    )
    stats = _get_parse_stats()
    return render_template("sms/history.html", logs=logs, stats=stats)


@sms_bp.route("/sms/parse-single", methods=["POST"])
@login_required
def parse_single():
    """AJAX — parse a single SMS and return JSON (used by the live preview widget)."""
    data = request.get_json(force=True)
    sms  = data.get("sms", "")
    if not sms.strip():
        return jsonify({"status": "failed", "error": "Empty SMS"})

    from app.ml.sms_parser import parse_sms
    result = parse_sms(sms)
    resp   = result.to_dict()

    if result.status == "success":
        clf = classify_transaction(result.merchant or "", result.merchant or "")
        cat = get_category_obj(clf["category"])
        resp["category"]    = clf["category"]
        resp["category_id"] = cat.id if cat else None
        resp["confidence"]  = clf["confidence"]

    return jsonify(resp)


# ── Helpers ────────────────────────────────────────────────────────────────────

def _log_sms(preview: dict, transaction_id: Optional[int] = None):
    """Write a SMSParseLog row."""
    txn_date = None
    if preview.get("txn_date"):
        try:
            txn_date = date.fromisoformat(preview["txn_date"])
        except (ValueError, TypeError):
            pass

    db.session.add(SMSParseLog(
        user_id=current_user.id,
        raw_sms=preview.get("raw_sms", "")[:500],
        parsed_amount=preview.get("amount"),
        parsed_merchant=preview.get("merchant"),
        parsed_date=txn_date,
        parsed_category=preview.get("category"),
        bank_detected=preview.get("bank"),
        parse_status=preview.get("status"),
        transaction_id=transaction_id,
    ))


def _get_parse_stats() -> dict:
    """Return quick stats for this user's SMS import history."""
    from sqlalchemy import func
    total   = SMSParseLog.query.filter_by(user_id=current_user.id).count()
    success = SMSParseLog.query.filter_by(user_id=current_user.id, parse_status="success").count()
    return {"total": total, "success": success}
