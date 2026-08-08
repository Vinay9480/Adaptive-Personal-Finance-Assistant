"""
Forecasting, PDF Reports & Goals Tests — Phase 8.
Run: pytest tests/test_forecast_reports.py -v
"""
import pytest
from datetime import date


@pytest.fixture(scope="module")
def app():
    from app import create_app
    flask_app = create_app("testing")
    with flask_app.app_context():
        from app.services.seed_service import run_all_seeds
        run_all_seeds(verbose=False)
    yield flask_app


def _login(client, email="demo@financeiq.com", pwd="demo123"):
    client.post("/login", data={"email": email, "password": pwd, "csrf_token": ""})


# ── Forecaster ─────────────────────────────────────────────────────────────────

class TestForecaster:
    def test_next_month_forecast_keys(self, app):
        with app.app_context():
            from app.ml.forecaster import forecast_next_month
            from app.models.user import User
            u = User.query.filter_by(email="demo@financeiq.com").first()
            f = forecast_next_month(u.id, u.monthly_income)
            for k in ["forecast","lr_forecast","rolling_avg","lower_bound",
                      "upper_bound","trend","proj_savings","proj_sav_rate","has_data"]:
                assert k in f, f"Missing key: {k}"

    def test_forecast_non_negative(self, app):
        with app.app_context():
            from app.ml.forecaster import forecast_next_month
            from app.models.user import User
            u = User.query.filter_by(email="demo@financeiq.com").first()
            f = forecast_next_month(u.id, u.monthly_income)
            assert f["forecast"] >= 0
            assert f["lower_bound"] >= 0
            assert f["proj_savings"] >= 0

    def test_confidence_interval_valid(self, app):
        with app.app_context():
            from app.ml.forecaster import forecast_next_month
            from app.models.user import User
            u = User.query.filter_by(email="demo@financeiq.com").first()
            f = forecast_next_month(u.id, u.monthly_income)
            if f["has_data"]:
                assert f["lower_bound"] <= f["forecast"] <= f["upper_bound"]

    def test_trajectory_returns_labels(self, app):
        with app.app_context():
            from app.ml.forecaster import forecast_trajectory
            from app.models.user import User
            u = User.query.filter_by(email="demo@financeiq.com").first()
            t = forecast_trajectory(u.id, n_months=3, monthly_income=u.monthly_income)
            assert "labels"    in t
            assert "actuals"   in t
            assert "forecasts" in t
            assert len(t["labels"]) == len(t["actuals"]) == len(t["forecasts"])

    def test_trajectory_3_future_points(self, app):
        with app.app_context():
            from app.ml.forecaster import forecast_trajectory
            from app.models.user import User
            u = User.query.filter_by(email="demo@financeiq.com").first()
            t = forecast_trajectory(u.id, n_months=3, monthly_income=u.monthly_income)
            if t["labels"]:
                assert len(t["future_forecasts"]) == 3

    def test_category_forecast_list(self, app):
        with app.app_context():
            from app.ml.forecaster import forecast_by_category
            from app.models.user import User
            u   = User.query.filter_by(email="demo@financeiq.com").first()
            res = forecast_by_category(u.id, u.monthly_income)
            assert isinstance(res, list)
            for item in res:
                assert "category" in item
                assert "forecast" in item
                assert "trend"    in item
                assert item["forecast"] >= 0

    def test_trend_direction_valid(self, app):
        with app.app_context():
            from app.ml.forecaster import forecast_next_month
            from app.models.user import User
            u = User.query.filter_by(email="demo@financeiq.com").first()
            f = forecast_next_month(u.id, u.monthly_income)
            assert f["trend"] in ["up", "down", "stable"]

    def test_empty_user_returns_no_data(self, app):
        with app.app_context():
            from app.ml.forecaster import forecast_next_month
            f = forecast_next_month(user_id=9999, monthly_income=50000)
            assert f["has_data"] is False
            assert f["forecast"] == 0

    def test_linear_trend_helper(self, app):
        from app.ml.forecaster import _linear_trend
        # Ascending values → positive slope
        m, b = _linear_trend([100, 200, 300, 400, 500])
        assert m > 0
        # Flat values → near-zero slope
        m2, b2 = _linear_trend([500, 500, 500])
        assert abs(m2) < 1

    def test_all_personalities_forecast(self, app):
        emails = ["demo@financeiq.com","riya@financeiq.com",
                  "priya@financeiq.com","arjun@financeiq.com"]
        with app.app_context():
            from app.ml.forecaster import forecast_next_month
            from app.models.user import User
            for email in emails:
                u = User.query.filter_by(email=email).first()
                f = forecast_next_month(u.id, u.monthly_income)
                assert "forecast" in f


# ── PDF Report Generation ──────────────────────────────────────────────────────

class TestPDFReport:
    def test_pdf_generated_successfully(self, app):
        from pathlib import Path
        with app.app_context():
            from app.models.user import User
            from app.models.transaction import Transaction
            from app.services.report_service import generate_monthly_report
            u   = User.query.filter_by(email="demo@financeiq.com").first()
            txn = Transaction.query.filter_by(user_id=u.id).order_by(Transaction.date.desc()).first()
            m, y = (txn.date.month, txn.date.year) if txn else (date.today().month, date.today().year)
            path = generate_monthly_report(u, m, y)
            assert Path(path).exists()
            assert path.endswith(".pdf")

    def test_pdf_has_content(self, app):
        from pathlib import Path
        with app.app_context():
            from app.models.user import User
            from app.models.transaction import Transaction
            from app.services.report_service import generate_monthly_report
            u   = User.query.filter_by(email="demo@financeiq.com").first()
            txn = Transaction.query.filter_by(user_id=u.id).order_by(Transaction.date.desc()).first()
            m, y = (txn.date.month, txn.date.year) if txn else (date.today().month, date.today().year)
            path = generate_monthly_report(u, m, y)
            size = Path(path).stat().st_size
            assert size > 1000   # at least 1KB

    def test_pdf_saved_to_db(self, app):
        with app.app_context():
            from app.models.user import User
            from app.models.transaction import Transaction
            from app.models.report import MonthlyReport
            from app.services.report_service import generate_monthly_report
            u   = User.query.filter_by(email="demo@financeiq.com").first()
            txn = Transaction.query.filter_by(user_id=u.id).order_by(Transaction.date.desc()).first()
            m, y = (txn.date.month, txn.date.year) if txn else (date.today().month, date.today().year)
            generate_monthly_report(u, m, y)
            rec = MonthlyReport.query.filter_by(user_id=u.id, month=m, year=y).first()
            assert rec is not None
            assert rec.pdf_path is not None

    def test_report_idempotent(self, app):
        """Generating twice should not create duplicate DB records."""
        with app.app_context():
            from app.models.user import User
            from app.models.transaction import Transaction
            from app.models.report import MonthlyReport
            from app.services.report_service import generate_monthly_report
            u   = User.query.filter_by(email="demo@financeiq.com").first()
            txn = Transaction.query.filter_by(user_id=u.id).order_by(Transaction.date.desc()).first()
            m, y = (txn.date.month, txn.date.year) if txn else (date.today().month, date.today().year)
            generate_monthly_report(u, m, y)
            generate_monthly_report(u, m, y)
            count = MonthlyReport.query.filter_by(user_id=u.id, month=m, year=y).count()
            assert count == 1


# ── Goals ──────────────────────────────────────────────────────────────────────

class TestGoals:
    def test_goals_page_loads(self, app):
        with app.test_client() as c:
            _login(c)
            resp = c.get("/goals")
            assert resp.status_code == 200
            assert b"Goals" in resp.data

    def test_add_goal(self, app):
        with app.test_client() as c:
            _login(c)
            resp = c.post("/goals/add", data={
                "goal_name":      "Test Goal",
                "target_amount":  "50000",
                "saved_amount":   "5000",
                "monthly_target": "5000",
                "csrf_token":     "",
            }, follow_redirects=True)
            assert resp.status_code == 200
            assert b"Test Goal" in resp.data or b"created" in resp.data.lower()

    def test_contribute_to_goal(self, app):
        with app.app_context():
            from app.models.goal import SavingsGoal
            from app.models.user import User
            u = User.query.filter_by(email="demo@financeiq.com").first()
            g = SavingsGoal.query.filter_by(user_id=u.id).first()
            if not g:
                pytest.skip("No goals for demo user")
            before = g.saved_amount
        with app.test_client() as c:
            _login(c)
            c.post(f"/goals/{g.id}/contribute", data={"amount": "1000"}, follow_redirects=True)
        with app.app_context():
            from app.models.goal import SavingsGoal
            from app.extensions import db
            g2 = db.session.get(SavingsGoal, g.id)
            assert g2.saved_amount >= before

    def test_goals_requires_login(self, app):
        with app.test_client() as c:
            resp = c.get("/goals", follow_redirects=False)
            assert resp.status_code == 302


# ── Forecast Routes ────────────────────────────────────────────────────────────

class TestForecastRoutes:
    def test_forecast_page_loads(self, app):
        with app.test_client() as c:
            _login(c)
            resp = c.get("/forecast")
            assert resp.status_code == 200
            assert b"Forecast" in resp.data

    def test_forecast_has_chart(self, app):
        with app.test_client() as c:
            _login(c)
            resp = c.get("/forecast")
            assert b"trajectoryChart" in resp.data

    def test_forecast_requires_login(self, app):
        with app.test_client() as c:
            resp = c.get("/forecast", follow_redirects=False)
            assert resp.status_code == 302

    def test_all_personalities_forecast_page(self, app):
        for email in ["demo@financeiq.com","riya@financeiq.com",
                      "priya@financeiq.com","arjun@financeiq.com"]:
            with app.test_client() as c:
                _login(c, email)
                resp = c.get("/forecast")
                assert resp.status_code == 200, f"Failed for {email}"


# ── Reports Routes ─────────────────────────────────────────────────────────────

class TestReportRoutes:
    def test_reports_page_loads(self, app):
        with app.test_client() as c:
            _login(c)
            resp = c.get("/reports")
            assert resp.status_code == 200
            assert b"Reports" in resp.data

    def test_generate_pdf_download(self, app):
        with app.app_context():
            from app.models.user import User
            from app.models.transaction import Transaction
            u   = User.query.filter_by(email="demo@financeiq.com").first()
            txn = Transaction.query.filter_by(user_id=u.id).order_by(Transaction.date.desc()).first()
            m   = txn.date.month if txn else date.today().month
            y   = txn.date.year  if txn else date.today().year
        with app.test_client() as c:
            _login(c)
            resp = c.get(f"/reports/generate/{m}/{y}")
            assert resp.status_code == 200
            assert resp.content_type == "application/pdf"

    def test_invalid_month_returns_400(self, app):
        with app.test_client() as c:
            _login(c)
            resp = c.get("/reports/generate/13/2026")
            assert resp.status_code == 400

    def test_reports_requires_login(self, app):
        with app.test_client() as c:
            resp = c.get("/reports", follow_redirects=False)
            assert resp.status_code == 302
