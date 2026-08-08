"""Forecasting routes."""

import json
from flask import Blueprint, render_template, jsonify
from flask_login import login_required, current_user

forecast_bp = Blueprint("forecast", __name__)


@forecast_bp.route("/forecast")
@login_required
def index():
    from app.ml.forecaster import forecast_next_month, forecast_trajectory, forecast_by_category
    fcast  = forecast_next_month(current_user.id, current_user.monthly_income or 0)
    traj   = forecast_trajectory(current_user.id, n_months=3,
                                  monthly_income=current_user.monthly_income or 0)
    by_cat = forecast_by_category(current_user.id,
                                   monthly_income=current_user.monthly_income or 0)

    chart_json = json.dumps({"trajectory": traj})
    return render_template("forecast/index.html",
                           fcast=fcast, by_cat=by_cat, chart_json=chart_json)
