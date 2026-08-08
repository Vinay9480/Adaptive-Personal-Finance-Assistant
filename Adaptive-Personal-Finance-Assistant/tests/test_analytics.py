"""
Analytics Service & Dashboard Tests — Phase 5.
Run: pytest tests/test_analytics.py -v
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


def _month_with_data(app):
    """Find a month that has transaction data for demo user."""
    with app.app_context():
        from app.models.transaction import Transaction
        from app.models.user import User
        user = User.query.filter_by(email="demo@financeiq.com").first()
        txn  = Transaction.query.filter_by(user_id=user.id).order_by(Transaction.date.desc()).first()
        if txn:
            return txn.date.month, txn.date.year, user
        return date.today().month, date.today().year, user


# ── KPI Tests ─────────────────────────────────────────────────────────────────

class TestMonthlyKPIs:
    def test_kpi_keys_present(self, app):
        m, y, user = _month_with_data(app)
        with app.app_context():
            from app.services.analytics_service import get_monthly_kpis
            from app.models.user import User
            u = User.query.filter_by(email="demo@financeiq.com").first()
            kpis = get_monthly_kpis(u.id, m, y, u.monthly_income)
            assert "income"       in kpis
            assert "expense"      in kpis
            assert "savings"      in kpis
            assert "savings_rate" in kpis
            assert "txn_count"    in kpis
            assert "avg_txn"      in kpis

    def test_savings_non_negative(self, app):
        m, y, user = _month_with_data(app)
        with app.app_context():
            from app.services.analytics_service import get_monthly_kpis
            from app.models.user import User
            u = User.query.filter_by(email="demo@financeiq.com").first()
            kpis = get_monthly_kpis(u.id, m, y, u.monthly_income)
            assert kpis["savings"] >= 0

    def test_savings_rate_between_0_and_100(self, app):
        m, y, user = _month_with_data(app)
        with app.app_context():
            from app.services.analytics_service import get_monthly_kpis
            from app.models.user import User
            u = User.query.filter_by(email="demo@financeiq.com").first()
            kpis = get_monthly_kpis(u.id, m, y, u.monthly_income)
            assert 0 <= kpis["savings_rate"] <= 100

    def test_txn_count_positive(self, app):
        m, y, user = _month_with_data(app)
        with app.app_context():
            from app.services.analytics_service import get_monthly_kpis
            from app.models.user import User
            u = User.query.filter_by(email="demo@financeiq.com").first()
            kpis = get_monthly_kpis(u.id, m, y, u.monthly_income)
            assert kpis["txn_count"] > 0

    def test_zero_income_no_crash(self, app):
        m, y, user = _month_with_data(app)
        with app.app_context():
            from app.services.analytics_service import get_monthly_kpis
            from app.models.user import User
            u = User.query.filter_by(email="demo@financeiq.com").first()
            kpis = get_monthly_kpis(u.id, m, y, monthly_income=0)
            assert kpis["savings_rate"] == 0


# ── Category Breakdown ────────────────────────────────────────────────────────

class TestCategoryBreakdown:
    def test_returns_categories(self, app):
        m, y, _ = _month_with_data(app)
        with app.app_context():
            from app.services.analytics_service import get_category_breakdown
            from app.models.user import User
            u = User.query.filter_by(email="demo@financeiq.com").first()
            result = get_category_breakdown(u.id, m, y)
            assert "categories" in result
            assert "labels"     in result
            assert "values"     in result
            assert "colors"     in result

    def test_pct_sums_to_100(self, app):
        m, y, _ = _month_with_data(app)
        with app.app_context():
            from app.services.analytics_service import get_category_breakdown
            from app.models.user import User
            u = User.query.filter_by(email="demo@financeiq.com").first()
            result = get_category_breakdown(u.id, m, y)
            total_pct = sum(c["pct"] for c in result["categories"])
            assert abs(total_pct - 100.0) < 1.0   # allow rounding error

    def test_labels_and_values_same_length(self, app):
        m, y, _ = _month_with_data(app)
        with app.app_context():
            from app.services.analytics_service import get_category_breakdown
            from app.models.user import User
            u = User.query.filter_by(email="demo@financeiq.com").first()
            result = get_category_breakdown(u.id, m, y)
            assert len(result["labels"]) == len(result["values"])

    def test_empty_month_returns_empty(self, app):
        with app.app_context():
            from app.services.analytics_service import get_category_breakdown
            result = get_category_breakdown(user_id=9999, month=1, year=2000)
            assert result["categories"] == []
            assert result["total"] == 0


# ── Monthly Trend ─────────────────────────────────────────────────────────────

class TestMonthlyTrend:
    def test_returns_6_months(self, app):
        with app.app_context():
            from app.services.analytics_service import get_monthly_trend
            from app.models.user import User
            u = User.query.filter_by(email="demo@financeiq.com").first()
            result = get_monthly_trend(u.id, n_months=6)
            assert len(result["labels"])   == 6
            assert len(result["expenses"]) == 6

    def test_all_values_non_negative(self, app):
        with app.app_context():
            from app.services.analytics_service import get_monthly_trend
            from app.models.user import User
            u = User.query.filter_by(email="demo@financeiq.com").first()
            result = get_monthly_trend(u.id, n_months=6)
            assert all(v >= 0 for v in result["expenses"])

    def test_custom_n_months(self, app):
        with app.app_context():
            from app.services.analytics_service import get_monthly_trend
            from app.models.user import User
            u = User.query.filter_by(email="demo@financeiq.com").first()
            result = get_monthly_trend(u.id, n_months=3)
            assert len(result["labels"]) == 3


# ── Daily Spending ────────────────────────────────────────────────────────────

class TestDailySpending:
    def test_returns_all_days(self, app):
        import calendar
        m, y, _ = _month_with_data(app)
        with app.app_context():
            from app.services.analytics_service import get_daily_spending
            from app.models.user import User
            u = User.query.filter_by(email="demo@financeiq.com").first()
            result = get_daily_spending(u.id, m, y)
            expected_days = calendar.monthrange(y, m)[1]
            assert len(result["labels"]) == expected_days
            assert len(result["values"]) == expected_days

    def test_all_values_non_negative(self, app):
        m, y, _ = _month_with_data(app)
        with app.app_context():
            from app.services.analytics_service import get_daily_spending
            from app.models.user import User
            u = User.query.filter_by(email="demo@financeiq.com").first()
            result = get_daily_spending(u.id, m, y)
            assert all(v >= 0 for v in result["values"])


# ── Top Merchants ─────────────────────────────────────────────────────────────

class TestTopMerchants:
    def test_returns_list(self, app):
        m, y, _ = _month_with_data(app)
        with app.app_context():
            from app.services.analytics_service import get_top_merchants
            from app.models.user import User
            u = User.query.filter_by(email="demo@financeiq.com").first()
            result = get_top_merchants(u.id, m, y)
            assert isinstance(result, list)

    def test_sorted_by_total_desc(self, app):
        m, y, _ = _month_with_data(app)
        with app.app_context():
            from app.services.analytics_service import get_top_merchants
            from app.models.user import User
            u = User.query.filter_by(email="demo@financeiq.com").first()
            result = get_top_merchants(u.id, m, y)
            totals = [r["total"] for r in result]
            assert totals == sorted(totals, reverse=True)

    def test_respects_limit(self, app):
        m, y, _ = _month_with_data(app)
        with app.app_context():
            from app.services.analytics_service import get_top_merchants
            from app.models.user import User
            u = User.query.filter_by(email="demo@financeiq.com").first()
            result = get_top_merchants(u.id, m, y, limit=3)
            assert len(result) <= 3


# ── Weekday Pattern ────────────────────────────────────────────────────────────

class TestWeekdayPattern:
    def test_returns_7_days(self, app):
        m, y, _ = _month_with_data(app)
        with app.app_context():
            from app.services.analytics_service import get_weekday_pattern
            from app.models.user import User
            u = User.query.filter_by(email="demo@financeiq.com").first()
            result = get_weekday_pattern(u.id, m, y)
            assert len(result["labels"])   == 7
            assert len(result["averages"]) == 7

    def test_labels_are_day_names(self, app):
        m, y, _ = _month_with_data(app)
        with app.app_context():
            from app.services.analytics_service import get_weekday_pattern
            from app.models.user import User
            u = User.query.filter_by(email="demo@financeiq.com").first()
            result = get_weekday_pattern(u.id, m, y)
            assert "Mon" in result["labels"]
            assert "Sun" in result["labels"]


# ── Essential Breakdown ────────────────────────────────────────────────────────

class TestEssentialBreakdown:
    def test_pcts_sum_to_100(self, app):
        m, y, _ = _month_with_data(app)
        with app.app_context():
            from app.services.analytics_service import get_essential_breakdown
            from app.models.user import User
            u = User.query.filter_by(email="demo@financeiq.com").first()
            result = get_essential_breakdown(u.id, m, y)
            total = result["essential_pct"] + result["non_essential_pct"]
            assert abs(total - 100.0) < 1.0

    def test_returns_expected_keys(self, app):
        m, y, _ = _month_with_data(app)
        with app.app_context():
            from app.services.analytics_service import get_essential_breakdown
            from app.models.user import User
            u = User.query.filter_by(email="demo@financeiq.com").first()
            result = get_essential_breakdown(u.id, m, y)
            for key in ["essential", "non_essential", "essential_pct", "non_essential_pct"]:
                assert key in result


# ── Full Bundle ────────────────────────────────────────────────────────────────

class TestDashboardBundle:
    def test_bundle_has_all_keys(self, app):
        m, y, _ = _month_with_data(app)
        with app.app_context():
            from app.services.analytics_service import get_dashboard_data
            from app.models.user import User
            u = User.query.filter_by(email="demo@financeiq.com").first()
            data = get_dashboard_data(u.id, m, y, u.monthly_income)
            for key in ["kpis","categories","trend","daily","merchants",
                        "weekday","payment","essential","budget"]:
                assert key in data, f"Missing key: {key}"

    def test_different_personality_types(self, app):
        """All 4 personality types should return valid data."""
        m, y, _ = _month_with_data(app)
        emails = ["demo@financeiq.com","riya@financeiq.com",
                  "priya@financeiq.com","arjun@financeiq.com"]
        with app.app_context():
            from app.services.analytics_service import get_dashboard_data
            from app.models.user import User
            for email in emails:
                u = User.query.filter_by(email=email).first()
                data = get_dashboard_data(u.id, m, y, u.monthly_income)
                assert data["kpis"]["txn_count"] >= 0


# ── Dashboard Route ────────────────────────────────────────────────────────────

class TestDashboardRoute:
    def _login(self, client):
        client.post("/login", data={
            "email": "demo@financeiq.com",
            "password": "demo123",
            "csrf_token": "",
        })

    def test_dashboard_loads(self, app):
        with app.test_client() as c:
            self._login(c)
            resp = c.get("/dashboard")
            assert resp.status_code == 200
            assert b"Dashboard" in resp.data

    def test_dashboard_has_charts(self, app):
        with app.test_client() as c:
            self._login(c)
            resp = c.get("/dashboard")
            # Chart.js canvas IDs should be in response
            assert b"donutChart"   in resp.data
            assert b"trendChart"   in resp.data
            assert b"dailyChart"   in resp.data
            assert b"weekdayChart" in resp.data

    def test_dashboard_month_navigation(self, app):
        with app.test_client() as c:
            self._login(c)
            resp = c.get("/dashboard?month=1&year=2026")
            assert resp.status_code == 200
            assert b"January" in resp.data

    def test_dashboard_requires_login(self, app):
        with app.test_client() as c:
            resp = c.get("/dashboard", follow_redirects=False)
            assert resp.status_code == 302

    def test_chart_json_in_response(self, app):
        with app.test_client() as c:
            self._login(c)
            resp = c.get("/dashboard")
            assert b"categories" in resp.data
            assert b"trend"      in resp.data

    def test_all_personalities_dashboard(self, app):
        """All 4 demo accounts must render the dashboard without error."""
        creds = [
            ("demo@financeiq.com",  "demo123"),
            ("riya@financeiq.com",  "demo123"),
            ("priya@financeiq.com", "demo123"),
            ("arjun@financeiq.com", "demo123"),
        ]
        for email, pwd in creds:
            with app.test_client() as c:
                c.post("/login", data={"email": email, "password": pwd, "csrf_token": ""})
                resp = c.get("/dashboard")
                assert resp.status_code == 200, f"Dashboard failed for {email}"
