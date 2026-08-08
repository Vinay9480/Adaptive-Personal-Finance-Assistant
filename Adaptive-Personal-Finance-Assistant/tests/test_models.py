"""
Tests for all SQLAlchemy models — Phase 2.
Run: pytest tests/test_models.py -v
"""

import pytest
from datetime import date
from app import create_app
from app.extensions import db as _db


@pytest.fixture(scope="module")
def app():
    """Create a test Flask app with in-memory SQLite — no persistent app context."""
    flask_app = create_app("testing")
    yield flask_app


@pytest.fixture(scope="module")
def seeded_app(app):
    """App with full demo data seeded."""
    with app.app_context():
        from app.services.seed_service import run_all_seeds
        run_all_seeds(verbose=False)
    return app


# ── User Model ─────────────────────────────────────────────────────────────────

class TestUserModel:
    def test_create_user(self, app):
        with app.app_context():
            from app.models.user import User
            u = User(email="test@example.com", full_name="Test User")
            u.set_password("secret123")
            _db.session.add(u)
            _db.session.commit()
            assert u.id is not None

    def test_password_hashing(self, app):
        with app.app_context():
            from app.models.user import User
            u = User.query.filter_by(email="test@example.com").first()
            assert u is not None
            assert u.check_password("secret123") is True
            assert u.check_password("wrongpass") is False

    def test_initials(self, app):
        with app.app_context():
            from app.models.user import User
            u = User(full_name="Vinay SC", email="v@test.com")
            assert u.initials == "VS"

    def test_display_name_from_fullname(self, app):
        with app.app_context():
            from app.models.user import User
            u = User(full_name="Priya Nair", email="p@test.com")
            assert u.display_name == "Priya"

    def test_display_name_from_email(self, app):
        with app.app_context():
            from app.models.user import User
            u = User(email="arjun@example.com")
            assert u.display_name == "arjun"

    def test_profile_completeness(self, app):
        with app.app_context():
            from app.models.user import User
            u = User(email="complete@test.com", full_name="Full Name",
                     age=25, occupation="Engineer", city="Hubli", monthly_income=50000)
            assert u.profile_completeness == 100

    def test_profile_incompleteness(self, app):
        with app.app_context():
            from app.models.user import User
            u = User(email="partial@test.com", full_name="Name Only")
            assert u.profile_completeness < 100


# ── Category Model ─────────────────────────────────────────────────────────────

class TestCategoryModel:
    def test_ten_categories_seeded(self, app):
        with app.app_context():
            from app.models.category import Category
            assert Category.query.count() == 10

    def test_essential_categories(self, app):
        with app.app_context():
            from app.models.category import Category
            essentials = Category.query.filter_by(is_essential=True).all()
            names = [c.name for c in essentials]
            assert "Food" in names
            assert "Transport" in names
            assert "Bills" in names

    def test_non_essential_categories(self, app):
        with app.app_context():
            from app.models.category import Category
            non_essential = Category.query.filter_by(is_essential=False).all()
            names = [c.name for c in non_essential]
            assert "Entertainment" in names
            assert "Shopping" in names


# ── Transaction Model ──────────────────────────────────────────────────────────

class TestTransactionModel:
    def test_create_transaction(self, app):
        with app.app_context():
            from app.models.user import User
            from app.models.transaction import Transaction
            from app.models.category import Category
            user = User.query.filter_by(email="test@example.com").first()
            cat  = Category.query.filter_by(name="Food").first()
            t = Transaction(
                user_id=user.id,
                date=date.today(),
                amount=450.0,
                merchant="Zomato",
                category_id=cat.id,
                payment_mode="UPI",
                source="manual",
            )
            _db.session.add(t)
            _db.session.commit()
            assert t.id is not None
            assert t.amount == 450.0

    def test_transaction_repr(self, app):
        with app.app_context():
            from app.models.transaction import Transaction
            t = Transaction.query.filter_by(merchant="Zomato").first()
            assert "Zomato" in repr(t)


# ── Budget Model ───────────────────────────────────────────────────────────────

class TestBudgetModel:
    def test_utilization_zero(self, app):
        with app.app_context():
            from app.models.budget import Budget
            b = Budget(budgeted_amount=5000, spent_amount=0)
            assert b.utilization_pct == 0

    def test_utilization_partial(self, app):
        with app.app_context():
            from app.models.budget import Budget
            b = Budget(budgeted_amount=5000, spent_amount=2500)
            assert b.utilization_pct == 50.0

    def test_utilization_over_budget(self, app):
        with app.app_context():
            from app.models.budget import Budget
            b = Budget(budgeted_amount=5000, spent_amount=6000)
            assert b.utilization_pct > 100

    def test_remaining(self, app):
        with app.app_context():
            from app.models.budget import Budget
            b = Budget(budgeted_amount=5000, spent_amount=1500)
            assert b.remaining == 3500.0


# ── SavingsGoal Model ──────────────────────────────────────────────────────────

class TestSavingsGoalModel:
    def test_progress_pct(self, app):
        with app.app_context():
            from app.models.goal import SavingsGoal
            g = SavingsGoal(target_amount=10000, saved_amount=2500)
            assert g.progress_pct == 25.0

    def test_progress_capped_at_100(self, app):
        with app.app_context():
            from app.models.goal import SavingsGoal
            g = SavingsGoal(target_amount=10000, saved_amount=15000)
            assert g.progress_pct == 100.0

    def test_remaining(self, app):
        with app.app_context():
            from app.models.goal import SavingsGoal
            g = SavingsGoal(target_amount=10000, saved_amount=3000)
            assert g.remaining == 7000.0

    def test_remaining_zero_when_achieved(self, app):
        with app.app_context():
            from app.models.goal import SavingsGoal
            g = SavingsGoal(target_amount=10000, saved_amount=10000)
            assert g.remaining == 0.0


# ── BehaviorProfile Model ──────────────────────────────────────────────────────

class TestBehaviorProfileModel:
    def test_meta_returns_for_all_types(self, app):
        with app.app_context():
            from app.models.behavior import BehaviorProfile
            for pt in ["Saver", "Balanced", "Impulsive", "Luxury"]:
                bp = BehaviorProfile(personality_type=pt)
                assert "icon" in bp.meta
                assert "color" in bp.meta
                assert "description" in bp.meta

    def test_meta_fallback_for_unknown(self, app):
        with app.app_context():
            from app.models.behavior import BehaviorProfile
            bp = BehaviorProfile(personality_type="Unknown")
            assert bp.meta["icon"] == "📊"


# ── AnomalyLog Model ───────────────────────────────────────────────────────────

class TestAnomalyLogModel:
    def test_risk_level_high(self, app):
        with app.app_context():
            from app.models.anomaly import AnomalyLog
            a = AnomalyLog(risk_score=0.9)
            assert a.risk_level == "High"
            assert a.risk_color == "danger"

    def test_risk_level_medium(self, app):
        with app.app_context():
            from app.models.anomaly import AnomalyLog
            a = AnomalyLog(risk_score=0.6)
            assert a.risk_level == "Medium"

    def test_risk_level_normal(self, app):
        with app.app_context():
            from app.models.anomaly import AnomalyLog
            a = AnomalyLog(risk_score=0.2)
            assert a.risk_level == "Normal"


# ── Seed Service ───────────────────────────────────────────────────────────────

class TestSeedService:
    def test_demo_users_exist(self, seeded_app):
        with seeded_app.app_context():
            from app.models.user import User
            emails = [
                "demo@financeiq.com",
                "riya@financeiq.com",
                "priya@financeiq.com",
                "arjun@financeiq.com",
                "admin@financeiq.com",
            ]
            for email in emails:
                assert User.query.filter_by(email=email).first() is not None, \
                    f"Missing demo user: {email}"

    def test_demo_user_passwords(self, seeded_app):
        with seeded_app.app_context():
            from app.models.user import User
            u = User.query.filter_by(email="demo@financeiq.com").first()
            assert u.check_password("demo123") is True
            assert u.check_password("wrongpass") is False

    def test_transactions_seeded(self, seeded_app):
        with seeded_app.app_context():
            from app.models.transaction import Transaction
            assert Transaction.query.count() > 0

    def test_budgets_seeded(self, seeded_app):
        with seeded_app.app_context():
            from app.models.budget import Budget
            assert Budget.query.count() > 0

    def test_goals_seeded(self, seeded_app):
        with seeded_app.app_context():
            from app.models.goal import SavingsGoal
            assert SavingsGoal.query.count() == 4

    def test_merchant_dictionary_seeded(self, seeded_app):
        with seeded_app.app_context():
            from app.models.category import MerchantDictionary
            assert MerchantDictionary.query.count() == 100

    def test_behavior_profiles_seeded(self, seeded_app):
        with seeded_app.app_context():
            from app.models.behavior import BehaviorProfile
            assert BehaviorProfile.query.count() == 4

    def test_seed_idempotent(self, seeded_app):
        """Running seeds twice should not duplicate rows."""
        with seeded_app.app_context():
            from app.models.user import User
            from app.services.seed_service import run_all_seeds
            count_before = User.query.count()
            run_all_seeds(verbose=False)
            count_after = User.query.count()
            assert count_before == count_after


# ── Jinja Filters ──────────────────────────────────────────────────────────────

class TestJinjaFilters:
    def test_inr_format_basic(self, app):
        with app.app_context():
            from app import create_app as _ca
            f = app.jinja_env.filters["inr"]
            assert f(1000) == "₹1,000.00"

    def test_inr_format_lakhs(self, app):
        with app.app_context():
            f = app.jinja_env.filters["inr"]
            assert f(100000) == "₹1,00,000.00"

    def test_inr_format_negative(self, app):
        with app.app_context():
            f = app.jinja_env.filters["inr"]
            assert f(-5000) == "-₹5,000.00"

    def test_inr_format_zero(self, app):
        with app.app_context():
            f = app.jinja_env.filters["inr"]
            assert f(0) == "₹0.00"

    def test_date_format(self, app):
        with app.app_context():
            f = app.jinja_env.filters["dateformat"]
            assert f(date(2026, 6, 19)) == "19 Jun 2026"
