"""Anomaly Detection routes."""

from datetime import date
from flask import Blueprint, render_template, jsonify, request, flash, redirect, url_for
from flask_login import login_required, current_user
from app.extensions import db

anomaly_bp = Blueprint("anomaly", __name__)


@anomaly_bp.route("/anomaly")
@login_required
def index():
    """Anomaly detection dashboard."""
    from app.ml.anomaly_detector import (
        score_user_transactions, train_anomaly_detector,
        IFOREST_PATH, SCALER_PATH_A, AnomalyDetector
    )
    from app.models.anomaly import AnomalyLog
    from app.models.transaction import Transaction

    today = date.today()

    # Ensure model is trained
    if not IFOREST_PATH.exists():
        train_anomaly_detector(verbose=False)
        AnomalyDetector.reset()

    # Score current month
    results = score_user_transactions(
        user_id=current_user.id,
        month=today.month, year=today.year,
        save_to_db=True,
    )

    # Fetch persisted anomaly logs for this user
    logs = (
        AnomalyLog.query
        .filter_by(user_id=current_user.id)
        .order_by(AnomalyLog.flagged_at.desc())
        .limit(20)
        .all()
    )

    # Stats
    total_scored  = len(results)
    total_flagged = sum(1 for r in results if r["is_anomaly"])
    high_risk     = sum(1 for r in results if r.get("risk_level") == "High")
    medium_risk   = sum(1 for r in results if r.get("risk_level") == "Medium")

    return render_template(
        "anomaly/index.html",
        logs=logs,
        results=results,
        stats={
            "total_scored":  total_scored,
            "total_flagged": total_flagged,
            "high_risk":     high_risk,
            "medium_risk":   medium_risk,
            "clean":         total_scored - total_flagged,
        },
    )


@anomaly_bp.route("/anomaly/scan", methods=["POST"])
@login_required
def scan():
    """AJAX — re-scan all transactions and return updated count."""
    from app.ml.anomaly_detector import (
        score_user_transactions, train_anomaly_detector,
        IFOREST_PATH, AnomalyDetector
    )
    if not IFOREST_PATH.exists():
        train_anomaly_detector(verbose=False)
        AnomalyDetector.reset()

    results  = score_user_transactions(current_user.id, save_to_db=True)
    flagged  = sum(1 for r in results if r["is_anomaly"])
    return jsonify({
        "total":   len(results),
        "flagged": flagged,
        "clean":   len(results) - flagged,
    })


@anomaly_bp.route("/anomaly/<int:log_id>/review", methods=["POST"])
@login_required
def mark_reviewed(log_id):
    """Mark an anomaly log as reviewed."""
    from app.models.anomaly import AnomalyLog
    log = AnomalyLog.query.filter_by(id=log_id, user_id=current_user.id).first_or_404()
    log.is_reviewed = True
    db.session.commit()
    flash("Anomaly marked as reviewed.", "success")
    return redirect(url_for("anomaly.index"))
