"""
Behavior Clustering & Health Score Tests — Phase 6.
Run: pytest tests/test_behavior.py -v
"""

import pytest
import numpy as np
from datetime import date


@pytest.fixture(scope="module")
def app():
    from app import create_app
    flask_app = create_app("testing")
    with flask_app.app_context():
        from app.services.seed_service import run_all_seeds
        run_all_seeds(verbose=False)
    yield flask_app


# ── Feature Extraction ─────────────────────────────────────────────────────────

class TestFeatureExtraction:
    def test_extracts_10_features(self, app):
        with app.app_context():
            from app.models.user import User
            from app.ml.behavior_model import extract_user_features
            from app.models.transaction import Transaction
            user = User.query.filter_by(email="demo@financeiq.com").first()
            txn  = Transaction.query.filter_by(user_id=user.id).order_by(Transaction.date.desc()).first()
            if txn:
                vec = extract_user_features(user.id, txn.date.month, txn.date.year, user.monthly_income)
                if vec is not None:
                    assert len(vec) == 10

    def test_features_in_valid_range(self, app):
        with app.app_context():
            from app.models.user import User
            from app.ml.behavior_model import extract_multi_month_features
            user = User.query.filter_by(email="demo@financeiq.com").first()
            vec  = extract_multi_month_features(user.id, user.monthly_income, n_months=3)
            if vec is not None:
                # expense_ratio (feature 0) should be 0-150
                assert 0 <= vec[0] <= 150
                # savings_rate (feature 1) should be 0-100
                assert 0 <= vec[1] <= 100
                # pcts should be 0-100
                for i in range(4, 10):
                    assert 0 <= vec[i] <= 100

    def test_insufficient_data_returns_none(self, app):
        with app.app_context():
            from app.ml.behavior_model import extract_user_features
            # User ID 9999 has no transactions
            result = extract_user_features(9999, date.today().month, date.today().year, 50000)
            assert result is None

    def test_multi_month_average(self, app):
        with app.app_context():
            from app.models.user import User
            from app.ml.behavior_model import extract_multi_month_features
            user = User.query.filter_by(email="riya@financeiq.com").first()
            vec  = extract_multi_month_features(user.id, user.monthly_income, n_months=3)
            # Impulsive user should have high transaction frequency (feature 3)
            if vec is not None:
                assert vec[3] > 0   # has transactions


# ── KMeans Training ───────────────────────────────────────────────────────────

class TestBehaviorModelTraining:
    def test_training_runs(self, app):
        with app.app_context():
            from app.ml.behavior_model import train_behavior_model, KMEANS_PATH, SCALER_PATH
            metrics = train_behavior_model(verbose=False)
            assert "n_samples"  in metrics
            assert "label_map"  in metrics
            assert "inertia"    in metrics
            assert KMEANS_PATH.exists()
            assert SCALER_PATH.exists()

    def test_label_map_has_4_personalities(self, app):
        with app.app_context():
            from app.ml.behavior_model import train_behavior_model
            metrics = train_behavior_model(verbose=False)
            labels  = set(metrics["label_map"].values())
            assert len(labels) == 4
            for expected in ["Saver", "Balanced", "Impulsive", "Luxury"]:
                assert expected in labels, f"Missing personality: {expected}"

    def test_inertia_positive(self, app):
        with app.app_context():
            from app.ml.behavior_model import train_behavior_model
            metrics = train_behavior_model(verbose=False)
            assert metrics["inertia"] > 0


# ── BehaviorClassifier Inference ──────────────────────────────────────────────

class TestBehaviorClassifier:
    @pytest.fixture(scope="class", autouse=True)
    def ensure_model(self, app):
        with app.app_context():
            from app.ml.behavior_model import train_behavior_model, BehaviorClassifier
            train_behavior_model(verbose=False)
            BehaviorClassifier.reset()

    def test_predict_returns_personality(self, app):
        with app.app_context():
            from app.ml.behavior_model import BehaviorClassifier
            clf     = BehaviorClassifier.get()
            # Saver-like features
            features = np.array([45, 55, 350, 30, 20, 80, 15, 5, 4, 8], dtype=float)
            result   = clf.predict(features)
            assert "personality" in result
            assert result["personality"] in ["Saver", "Balanced", "Impulsive", "Luxury"]

    def test_predict_has_distances(self, app):
        with app.app_context():
            from app.ml.behavior_model import BehaviorClassifier
            clf     = BehaviorClassifier.get()
            features = np.array([70, 30, 500, 45, 35, 65, 20, 10, 8, 10], dtype=float)
            result   = clf.predict(features)
            assert "distances" in result
            assert len(result["distances"]) == 4

    def test_saver_features_classify_correctly(self, app):
        with app.app_context():
            from app.ml.behavior_model import BehaviorClassifier
            clf      = BehaviorClassifier.get()
            # Strong saver: low expense, high savings, low avg amount
            saver_features = np.array([35, 65, 200, 25, 10, 90, 10, 3, 2, 5], dtype=float)
            result         = clf.predict(saver_features)
            assert result["personality"] in ["Saver", "Balanced"]

    def test_luxury_features_classify_correctly(self, app):
        with app.app_context():
            from app.ml.behavior_model import BehaviorClassifier
            clf           = BehaviorClassifier.get()
            luxury_features = np.array([98, 2, 2500, 30, 75, 25, 20, 30, 15, 10], dtype=float)
            result          = clf.predict(luxury_features)
            assert result["personality"] in ["Luxury", "Impulsive"]

    def test_singleton_pattern(self, app):
        with app.app_context():
            from app.ml.behavior_model import BehaviorClassifier
            clf1 = BehaviorClassifier.get()
            clf2 = BehaviorClassifier.get()
            assert clf1 is clf2

    def test_reset_clears_singleton(self, app):
        with app.app_context():
            from app.ml.behavior_model import BehaviorClassifier
            BehaviorClassifier.reset()
            assert BehaviorClassifier._instance is None
            clf = BehaviorClassifier.get()   # re-loads
            assert clf is not None


# ── Health Score ───────────────────────────────────────────────────────────────

class TestHealthScore:
    def _get_month(self, app):
        with app.app_context():
            from app.models.transaction import Transaction
            from app.models.user import User
            u   = User.query.filter_by(email="demo@financeiq.com").first()
            txn = Transaction.query.filter_by(user_id=u.id).order_by(Transaction.date.desc()).first()
            return (txn.date.month, txn.date.year, u) if txn else (date.today().month, date.today().year, u)

    def test_score_between_0_and_100(self, app):
        m, y, u = self._get_month(app)
        with app.app_context():
            from app.ml.behavior_model import compute_health_score
            from app.models.user import User
            u2 = User.query.filter_by(email="demo@financeiq.com").first()
            result = compute_health_score(u2.id, m, y, u2.monthly_income)
            assert 0 <= result["score"] <= 100

    def test_has_required_keys(self, app):
        m, y, u = self._get_month(app)
        with app.app_context():
            from app.ml.behavior_model import compute_health_score
            from app.models.user import User
            u2 = User.query.filter_by(email="demo@financeiq.com").first()
            result = compute_health_score(u2.id, m, y, u2.monthly_income)
            for key in ["score", "grade", "components", "raw", "tip"]:
                assert key in result, f"Missing key: {key}"

    def test_grade_valid(self, app):
        m, y, u = self._get_month(app)
        with app.app_context():
            from app.ml.behavior_model import compute_health_score
            from app.models.user import User
            u2 = User.query.filter_by(email="demo@financeiq.com").first()
            result = compute_health_score(u2.id, m, y, u2.monthly_income)
            assert result["grade"] in ["A+", "A", "B+", "B", "C", "D", "F"]

    def test_components_each_0_to_100(self, app):
        m, y, u = self._get_month(app)
        with app.app_context():
            from app.ml.behavior_model import compute_health_score
            from app.models.user import User
            u2 = User.query.filter_by(email="demo@financeiq.com").first()
            result = compute_health_score(u2.id, m, y, u2.monthly_income)
            for comp, val in result["components"].items():
                assert 0 <= val <= 100, f"Component {comp}={val} out of range"

    def test_no_data_returns_zero(self, app):
        with app.app_context():
            from app.ml.behavior_model import compute_health_score
            result = compute_health_score(9999, date.today().month, date.today().year, 50000)
            assert result["score"] == 0

    def test_scoring_functions(self, app):
        from app.ml.behavior_model import (
            _score_savings_rate, _score_expense_ratio, _score_essential_ratio
        )
        assert _score_savings_rate(30)  == 100
        assert _score_savings_rate(0)   == 0
        assert _score_expense_ratio(60) == 100
        assert _score_expense_ratio(120) < 20
        assert _score_essential_ratio(70) == 100
        assert _score_essential_ratio(0)  == 0

    def test_saver_has_higher_score_than_impulsive(self, app):
        m, y, _ = self._get_month(app)
        with app.app_context():
            from app.ml.behavior_model import compute_health_score
            from app.models.user import User
            saver    = User.query.filter_by(email="priya@financeiq.com").first()
            impulsive = User.query.filter_by(email="riya@financeiq.com").first()
            s_score  = compute_health_score(saver.id,    m, y, saver.monthly_income)["score"]
            i_score  = compute_health_score(impulsive.id, m, y, impulsive.monthly_income)["score"]
            assert s_score >= i_score, f"Saver({s_score}) should score ≥ Impulsive({i_score})"


# ── Behavior Service ───────────────────────────────────────────────────────────

class TestBehaviorService:
    def test_compute_and_save_creates_profile(self, app):
        with app.app_context():
            from app.models.user import User
            from app.services.behavior_service import compute_and_save_profile
            from app.models.behavior import BehaviorProfile
            user = User.query.filter_by(email="demo@financeiq.com").first()
            profile = compute_and_save_profile(user)
            assert profile is not None
            assert profile.personality_type in ["Saver", "Balanced", "Impulsive", "Luxury"]
            assert 0 <= profile.health_score <= 100
            db_profile = BehaviorProfile.query.filter_by(user_id=user.id).first()
            assert db_profile is not None

    def test_profile_persisted_to_db(self, app):
        with app.app_context():
            from app.models.user import User
            from app.services.behavior_service import compute_and_save_profile
            from app.models.behavior import BehaviorProfile
            user = User.query.filter_by(email="riya@financeiq.com").first()
            compute_and_save_profile(user)
            stored = BehaviorProfile.query.filter_by(user_id=user.id).first()
            assert stored.personality_type is not None
            assert stored.last_updated is not None

    def test_get_behavior_page_data_keys(self, app):
        with app.app_context():
            from app.models.user import User
            from app.services.behavior_service import get_behavior_page_data
            user = User.query.filter_by(email="demo@financeiq.com").first()
            data = get_behavior_page_data(user)
            for key in ["profile", "health", "kpis", "categories", "radar",
                        "all_personalities", "has_data"]:
                assert key in data, f"Missing key: {key}"

    def test_radar_has_5_dimensions(self, app):
        with app.app_context():
            from app.models.user import User
            from app.services.behavior_service import get_behavior_page_data
            user = User.query.filter_by(email="demo@financeiq.com").first()
            data = get_behavior_page_data(user)
            assert len(data["radar"]["labels"])  == 5
            assert len(data["radar"]["values"])  == 5
            assert len(data["radar"]["ideal"])   == 5

    def test_all_4_personalities_computed(self, app):
        with app.app_context():
            from app.models.user import User
            from app.services.behavior_service import compute_and_save_profile
            emails = ["demo@financeiq.com", "riya@financeiq.com",
                      "priya@financeiq.com", "arjun@financeiq.com"]
            types  = set()
            for email in emails:
                user    = User.query.filter_by(email=email).first()
                profile = compute_and_save_profile(user)
                types.add(profile.personality_type)
            # All 4 users should have valid personality types
            assert all(t in ["Saver", "Balanced", "Impulsive", "Luxury"] for t in types)


# ── Behavior Routes ────────────────────────────────────────────────────────────

class TestBehaviorRoutes:
    def _login(self, client, email="demo@financeiq.com", pwd="demo123"):
        client.post("/login", data={"email": email, "password": pwd, "csrf_token": ""})

    def test_behavior_page_loads(self, app):
        with app.test_client() as c:
            self._login(c)
            resp = c.get("/behavior")
            assert resp.status_code == 200
            assert b"Personality" in resp.data

    def test_behavior_has_radar_chart(self, app):
        with app.test_client() as c:
            self._login(c)
            resp = c.get("/behavior")
            assert b"radarChart" in resp.data

    def test_behavior_requires_login(self, app):
        with app.test_client() as c:
            resp = c.get("/behavior", follow_redirects=False)
            assert resp.status_code == 302

    def test_refresh_endpoint(self, app):
        with app.test_client() as c:
            self._login(c)
            resp = c.post("/behavior/refresh")
            assert resp.status_code == 200
            data = resp.get_json()
            assert "personality"  in data
            assert "health_score" in data
            assert "grade"        in data

    def test_all_personalities_page(self, app):
        creds = [("demo@financeiq.com","demo123"),("riya@financeiq.com","demo123"),
                 ("priya@financeiq.com","demo123"),("arjun@financeiq.com","demo123")]
        for email, pwd in creds:
            with app.test_client() as c:
                self._login(c, email, pwd)
                resp = c.get("/behavior")
                assert resp.status_code == 200, f"Failed for {email}"
                assert b"Personality" in resp.data
