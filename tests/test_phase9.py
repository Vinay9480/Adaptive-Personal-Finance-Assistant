"""
Phase 9 — Final Polish Tests.
Profile, Budget, Full Integration, End-to-End Feature Checklist.
Run: pytest tests/test_phase9.py -v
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


# ── Profile Routes ─────────────────────────────────────────────────────────────

class TestProfile:
    def test_profile_page_loads(self, app):
        with app.test_client() as c:
            _login(c)
            resp = c.get("/profile")
            assert resp.status_code == 200
            assert b"Profile" in resp.data

    def test_profile_shows_user_data(self, app):
        with app.test_client() as c:
            _login(c)
            resp = c.get("/profile")
            assert b"Rahul" in resp.data or b"demo" in resp.data.lower()

    def test_profile_update(self, app):
        with app.test_client() as c:
            _login(c)
            resp = c.post("/profile", data={
                "full_name":      "Rahul Sharma Updated",
                "age":            "27",
                "occupation":     "Senior Engineer",
                "city":           "Bengaluru",
                "monthly_income": "80000",
                "avatar_color":   "#6C63FF",
                "csrf_token":     "",
            }, follow_redirects=True)
            assert resp.status_code == 200
            assert b"updated" in resp.data.lower()

    def test_profile_requires_login(self, app):
        with app.test_client() as c:
            resp = c.get("/profile", follow_redirects=False)
            assert resp.status_code == 302

    def test_change_password_wrong_current(self, app):
        with app.test_client() as c:
            _login(c)
            resp = c.post("/profile/change-password", data={
                "current_password": "wrongpassword",
                "new_password":     "newpass123",
                "confirm_password": "newpass123",
                "csrf_token":       "",
            }, follow_redirects=True)
            assert b"incorrect" in resp.data.lower()

    def test_profile_completeness_increases(self, app):
        with app.app_context():
            from app.models.user import User
            u = User.query.filter_by(email="demo@financeiq.com").first()
            assert u.profile_completeness > 0


# ── Budget Routes ──────────────────────────────────────────────────────────────

class TestBudget:
    def test_budget_page_loads(self, app):
        with app.test_client() as c:
            _login(c)
            resp = c.get("/budget")
            assert resp.status_code == 200
            assert b"Budget" in resp.data

    def test_budget_requires_login(self, app):
        with app.test_client() as c:
            resp = c.get("/budget", follow_redirects=False)
            assert resp.status_code == 302

    def test_budget_save(self, app):
        with app.app_context():
            from app.models.category import Category
            cats = Category.query.all()
        with app.test_client() as c:
            _login(c)
            data = {"csrf_token": ""}
            for cat in cats[:3]:
                data[f"budget_{cat.id}"] = "5000"
            resp = c.post("/budget/save", data=data, follow_redirects=True)
            assert resp.status_code == 200

    def test_budget_ai_suggest(self, app):
        with app.test_client() as c:
            _login(c)
            resp = c.get("/budget/suggest")
            assert resp.status_code == 200
            data = resp.get_json()
            assert "suggestions" in data
            assert "personality" in data
            assert len(data["suggestions"]) > 0

    def test_budget_suggest_sums_to_income(self, app):
        with app.test_client() as c:
            _login(c)
            resp = c.get("/budget/suggest")
            d    = resp.get_json()
            total = sum(d["suggestions"].values())
            # Total suggested should be < monthly income
            with app.app_context():
                from app.models.user import User
                u = User.query.filter_by(email="demo@financeiq.com").first()
                assert total <= u.monthly_income * 1.1

    def test_budget_all_personalities(self, app):
        for email in ["demo@financeiq.com","riya@financeiq.com",
                      "priya@financeiq.com","arjun@financeiq.com"]:
            with app.test_client() as c:
                _login(c, email, "demo123")
                resp = c.get("/budget/suggest")
                d    = resp.get_json()
                assert d["personality"] in ["Balanced","Impulsive","Saver","Luxury"]


# ── Full Route Smoke Test ──────────────────────────────────────────────────────

class TestAllRoutes200:
    """Every navigable page must return 200 for a logged-in demo user."""

    ROUTES = [
        "/dashboard",
        "/transactions",
        "/transactions/add",
        "/sms",
        "/sms/history",
        "/behavior",
        "/anomaly",
        "/advisor",
        "/forecast",
        "/reports",
        "/goals",
        "/budget",
        "/profile",
    ]

    def test_all_routes_return_200(self, app):
        with app.test_client() as c:
            _login(c)
            for route in self.ROUTES:
                resp = c.get(route)
                assert resp.status_code == 200, f"Route {route} returned {resp.status_code}"

    def test_all_routes_impulsive_user(self, app):
        with app.test_client() as c:
            _login(c, "riya@financeiq.com")
            for route in self.ROUTES:
                resp = c.get(route)
                assert resp.status_code == 200, f"Route {route} returned {resp.status_code} for riya"

    def test_unauthenticated_redirects(self, app):
        protected = ["/dashboard", "/transactions", "/behavior", "/forecast"]
        with app.test_client() as c:
            for route in protected:
                resp = c.get(route, follow_redirects=False)
                assert resp.status_code == 302, f"{route} should redirect when not logged in"
                assert "/login" in resp.headers["Location"]


# ── End-to-End Feature Checklist ─────────────────────────────────────────────────────────────

class TestFeatureChecklist:
    """
    Verifies every core feature works end-to-end.
    These cover the full feature set described in the README.
    """

    def test_fc01_registration_works(self, app):
        with app.test_client() as c:
            resp = c.post("/register", data={
                "full_name": "QA Test", "email": "qa_check@test.com",
                "password": "test1234", "confirm": "test1234", "csrf_token": ""
            }, follow_redirects=True)
            assert resp.status_code == 200

    def test_fc02_login_works(self, app):
        with app.test_client() as c:
            resp = c.post("/login", data={
                "email": "demo@financeiq.com", "password": "demo123", "csrf_token": ""
            }, follow_redirects=True)
            assert resp.status_code == 200

    def test_fc03_dashboard_loads_with_charts(self, app):
        with app.test_client() as c:
            _login(c)
            resp = c.get("/dashboard")
            html = resp.data.decode()
            assert "donutChart"   in html
            assert "trendChart"   in html
            assert "dailyChart"   in html
            assert "weekdayChart" in html

    def test_fc04_nlp_auto_classify(self, app):
        with app.app_context():
            from app.services.classifier_service import classify_transaction
            result = classify_transaction("Zomato food delivery", "Zomato")
            assert result["category"] == "Food"
            assert result["confidence"] > 0.5

    def test_fc05_sms_parser_works(self, app):
        from app.ml.sms_parser import parse_sms
        r = parse_sms("SBI A/c XX1234 debited by Rs.850 on 15-Jun-26 at ZOMATO. Avl Bal Rs.12,450")
        assert r.status == "success"
        assert r.amount == 850.0
        assert r.bank   == "SBI"

    def test_fc06_behavior_clustering_assigns_type(self, app):
        with app.app_context():
            from app.models.user import User
            from app.services.behavior_service import compute_and_save_profile
            u = User.query.filter_by(email="demo@financeiq.com").first()
            p = compute_and_save_profile(u)
            assert p.personality_type in ["Saver", "Balanced", "Impulsive", "Luxury"]

    def test_fc07_health_score_0_to_100(self, app):
        with app.app_context():
            from app.models.user import User
            from app.models.transaction import Transaction
            from app.ml.behavior_model import compute_health_score
            u   = User.query.filter_by(email="demo@financeiq.com").first()
            txn = Transaction.query.filter_by(user_id=u.id).order_by(Transaction.date.desc()).first()
            if txn:
                h = compute_health_score(u.id, txn.date.month, txn.date.year, u.monthly_income)
                assert 0 <= h["score"] <= 100
                assert h["grade"] in ["A+","A","B+","B","C","D","F"]

    def test_fc08_isolation_forest_scores_transactions(self, app):
        with app.app_context():
            from app.models.user import User
            from app.models.transaction import Transaction
            from app.ml.anomaly_detector import score_user_transactions
            u       = User.query.filter_by(email="demo@financeiq.com").first()
            txn     = Transaction.query.filter_by(user_id=u.id).order_by(Transaction.date.desc()).first()
            if txn:
                results = score_user_transactions(u.id, month=txn.date.month,
                                                  year=txn.date.year, save_to_db=False)
                assert all(0 <= r["risk_score"] <= 1 for r in results)

    def test_fc09_recommendations_generated(self, app):
        with app.app_context():
            from app.models.user import User
            from app.models.transaction import Transaction
            from app.services.recommendation_service import generate_recommendations
            u   = User.query.filter_by(email="demo@financeiq.com").first()
            txn = Transaction.query.filter_by(user_id=u.id).order_by(Transaction.date.desc()).first()
            if txn:
                recs = generate_recommendations(u, txn.date.month, txn.date.year)
                assert len(recs) > 0
                assert all(r.priority in [1, 2, 3] for r in recs)

    def test_vc10_linear_regression_forecast(self, app):
        with app.app_context():
            from app.models.user import User
            from app.ml.forecaster import forecast_next_month
            u = User.query.filter_by(email="demo@financeiq.com").first()
            f = forecast_next_month(u.id, u.monthly_income)
            assert "forecast" in f
            assert f["forecast"] >= 0

    def test_vc11_pdf_report_generated(self, app):
        from pathlib import Path
        with app.app_context():
            from app.models.user import User
            from app.models.transaction import Transaction
            from app.services.report_service import generate_monthly_report
            u   = User.query.filter_by(email="demo@financeiq.com").first()
            txn = Transaction.query.filter_by(user_id=u.id).order_by(Transaction.date.desc()).first()
            if txn:
                path = generate_monthly_report(u, txn.date.month, txn.date.year)
                assert Path(path).exists()
                assert Path(path).stat().st_size > 500

    def test_vc12_all_5_demo_accounts_work(self, app):
        creds = [
            ("demo@financeiq.com",  "demo123"),
            ("riya@financeiq.com",  "demo123"),
            ("priya@financeiq.com", "demo123"),
            ("arjun@financeiq.com", "demo123"),
            ("admin@financeiq.com", "admin123"),
        ]
        for email, pwd in creds:
            with app.test_client() as c:
                resp = c.post("/login", data={
                    "email": email, "password": pwd, "csrf_token": ""
                }, follow_redirects=True)
                assert resp.status_code == 200, f"Login failed for {email}"

    def test_vc13_inr_formatter_works(self, app):
        with app.app_context():
            f = app.jinja_env.filters["inr"]
            assert f(100000) == "₹1,00,000.00"
            assert f(75000)  == "₹75,000.00"
            assert f(0)      == "₹0.00"
            assert f(-5000)  == "-₹5,000.00"

    def test_vc14_10_categories_seeded(self, app):
        with app.app_context():
            from app.models.category import Category
            assert Category.query.count() == 10

    def test_vc15_100_merchants_seeded(self, app):
        with app.app_context():
            from app.models.category import MerchantDictionary
            assert MerchantDictionary.query.count() == 100

    def test_vc16_db_has_11_tables(self, app):
        with app.app_context():
            from app.extensions import db
            from sqlalchemy import inspect
            tables = inspect(db.engine).get_table_names()
            assert len(tables) == 11

    def test_vc17_savings_goals_crud(self, app):
        with app.test_client() as c:
            _login(c)
            resp = c.post("/goals/add", data={
                "goal_name": "Test Goal", "target_amount": "10000",
                "saved_amount": "0", "csrf_token": ""
            }, follow_redirects=True)
            assert resp.status_code == 200

    def test_vc18_budget_ai_suggestions(self, app):
        with app.test_client() as c:
            _login(c)
            resp = c.get("/budget/suggest")
            d    = resp.get_json()
            assert "suggestions" in d
            assert len(d["suggestions"]) >= 8

    def test_vc19_transaction_add_with_classify(self, app):
        with app.test_client() as c:
            _login(c)
            resp = c.post("/transactions/classify-ajax",
                          json={"description": "Zomato food order", "merchant": "Zomato"})
            d = resp.get_json()
            assert d["category"] == "Food"
            assert d["category_id"] is not None

    def test_vc20_sms_live_parse_ajax(self, app):
        with app.test_client() as c:
            _login(c)
            resp = c.post("/sms/parse-single",
                          json={"sms": "HDFC Card XX5678 used for Rs.1,299 at Netflix on 15-Jun-26"})
            d = resp.get_json()
            assert d["status"] == "success"
            assert d["bank"] == "HDFC"
            assert d["amount"] == 1299.0
