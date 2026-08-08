"""AI Advisor / Budget Recommendations routes."""

from flask import Blueprint, render_template, jsonify, request
from flask_login import login_required, current_user
from app.extensions import db

advisor_bp = Blueprint("advisor", __name__)


@advisor_bp.route("/advisor")
@login_required
def index():
    """Budget recommendations and AI advisor page."""
    from app.services.recommendation_service import get_recommendations_page_data
    data = get_recommendations_page_data(current_user)
    return render_template("advisor/index.html", data=data)


@advisor_bp.route("/advisor/mark-read/<int:rec_id>", methods=["POST"])
@login_required
def mark_read(rec_id):
    """Mark a recommendation as read."""
    from app.models.recommendation import Recommendation
    rec = Recommendation.query.filter_by(id=rec_id, user_id=current_user.id).first_or_404()
    rec.is_read = True
    db.session.commit()
    return jsonify({"status": "ok"})


@advisor_bp.route("/advisor/refresh", methods=["POST"])
@login_required
def refresh():
    """Regenerate recommendations and return count."""
    from app.services.recommendation_service import generate_recommendations
    from datetime import date
    today = date.today()
    recs  = generate_recommendations(current_user, today.month, today.year)
    total_saving = sum(r.potential_saving for r in recs)
    return jsonify({
        "count":         len(recs),
        "total_saving":  round(total_saving, 2),
        "high_priority": sum(1 for r in recs if r.priority == 1),
    })
