"""
Behavior routes — spending personality & health score pages.

Endpoints:
  GET  /behavior           personality page with radar chart
  POST /behavior/refresh   re-compute profile on demand (AJAX)
"""

import json
from flask import Blueprint, render_template, jsonify, request
from flask_login import login_required, current_user

behavior_bp = Blueprint("behavior", __name__)


@behavior_bp.route("/behavior")
@login_required
def index():
    from app.services.behavior_service import get_behavior_page_data
    data       = get_behavior_page_data(current_user)
    meta_color = data["profile"].meta.get("color", "#6C63FF")
    chart_json = json.dumps({
        "radar":      data["radar"],
        "categories": data["categories"],
        "meta_color": meta_color,
    })
    return render_template("behavior/index.html", data=data,
                           chart_json=chart_json, meta_color=meta_color)


@behavior_bp.route("/behavior/refresh", methods=["POST"])
@login_required
def refresh():
    """Re-run clustering + health score and return JSON."""
    from app.services.behavior_service import compute_and_save_profile
    from app.ml.behavior_model import compute_health_score
    from datetime import date

    profile = compute_and_save_profile(current_user)
    today   = date.today()
    health  = compute_health_score(
        current_user.id, today.month, today.year,
        current_user.monthly_income or 0
    )

    return jsonify({
        "personality": profile.personality_type,
        "health_score": profile.health_score,
        "grade":        health["grade"],
        "tip":          health["tip"],
        "scores": {
            "savings":    profile.savings_score,
            "discipline": profile.discipline_score,
            "risk":       profile.risk_score,
            "luxury":     profile.luxury_score,
            "impulse":    profile.impulse_score,
        },
    })
