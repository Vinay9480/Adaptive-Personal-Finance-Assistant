"""Application factory for the Adaptive Personal Finance Assistant."""

import os
from pathlib import Path
from flask import Flask
from config import config


def create_app(config_name: str = None) -> Flask:
    """Create and configure a Flask application instance."""
    if config_name is None:
        config_name = os.environ.get("FLASK_ENV", "development")

    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config[config_name])

    # Ensure instance folder exists
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)

    # Init extensions
    from app.extensions import db, login_manager, bcrypt
    db.init_app(app)
    login_manager.init_app(app)
    bcrypt.init_app(app)

    # Register blueprints
    from app.routes.auth import auth_bp
    from app.routes.dashboard import dashboard_bp
    from app.routes.transactions import transactions_bp
    from app.routes.sms import sms_bp
    from app.routes.behavior import behavior_bp
    from app.routes.anomaly import anomaly_bp
    from app.routes.advisor import advisor_bp
    from app.routes.forecast import forecast_bp
    from app.routes.reports import reports_bp
    from app.routes.goals import goals_bp
    from app.routes.profile import profile_bp
    from app.routes.budget import budget_bp
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(transactions_bp)
    app.register_blueprint(sms_bp)
    app.register_blueprint(behavior_bp)
    app.register_blueprint(anomaly_bp)
    app.register_blueprint(advisor_bp)
    app.register_blueprint(forecast_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(goals_bp)
    app.register_blueprint(profile_bp)
    app.register_blueprint(budget_bp)

    # Create tables and auto-seed on first run
    with app.app_context():
        import app.models as _models  # noqa: F401
        db.create_all()
        _seed_categories()
        _auto_seed_if_fresh()

    # Custom error pages
    from flask import render_template

    @app.errorhandler(404)
    def not_found(e):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def server_error(e):
        return render_template("errors/500.html"), 500

    # Jinja helpers
    @app.template_filter("inr")
    def inr_format(value):
        """Format a number as Indian Rupee string: ₹1,23,456.00"""
        try:
            value = float(value)
        except (TypeError, ValueError):
            return "₹0.00"
        s = f"{abs(value):.2f}"
        integer_part, decimal_part = s.split(".")
        # Indian grouping: last 3 digits, then groups of 2
        if len(integer_part) > 3:
            last3 = integer_part[-3:]
            rest = integer_part[:-3]
            groups = []
            while len(rest) > 2:
                groups.append(rest[-2:])
                rest = rest[:-2]
            if rest:
                groups.append(rest)
            groups.reverse()
            integer_part = ",".join(groups) + "," + last3
        prefix = "-₹" if value < 0 else "₹"
        return f"{prefix}{integer_part}.{decimal_part}"

    @app.template_filter("dateformat")
    def date_format(value, fmt="%d %b %Y"):
        """Format a date as '27 Feb 2026'."""
        if value is None:
            return ""
        try:
            return value.strftime(fmt)
        except AttributeError:
            return str(value)

    return app


def _auto_seed_if_fresh():
    """Run full seed automatically when DB has no users yet (first launch)."""
    from app.models.user import User
    if User.query.count() == 0:
        try:
            from app.services.seed_service import run_all_seeds
            run_all_seeds(verbose=False)
        except Exception as e:
            import warnings
            warnings.warn(f"Auto-seed failed: {e}")


def _seed_categories():
    """Seed the 10 default categories if they don't exist yet."""
    from app.models.category import Category
    from app.extensions import db

    CATEGORIES = [
        ("Food",          "🍕", "#EF4444", True),
        ("Groceries",     "🛒", "#22C55E", True),
        ("Transport",     "🚗", "#3B82F6", True),
        ("Bills",         "🧾", "#8B5CF6", True),
        ("Shopping",      "🛍️",  "#F59E0B", False),
        ("Entertainment", "🎬", "#EC4899", False),
        ("Healthcare",    "💊", "#14B8A6", True),
        ("Education",     "📚", "#06B6D4", True),
        ("Travel",        "✈️",  "#F97316", False),
        ("Others",        "📦", "#6B7280", False),
    ]

    for name, icon, color, essential in CATEGORIES:
        if not Category.query.filter_by(name=name).first():
            db.session.add(Category(name=name, icon=icon, color=color, is_essential=essential))
    db.session.commit()
