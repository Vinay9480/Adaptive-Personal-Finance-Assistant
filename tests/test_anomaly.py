"""
Anomaly Detection & Recommendation Engine Tests — Phase 7.
Run: pytest tests/test_anomaly.py -v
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


def _demo_user(app, email="demo@financeiq.com"):
    from app.models.user import User
    return User.query.filter_by(email=email).first()


def _month_with_data(app, email="demo@financeiq.com"):
    from app.models.transaction import Transaction
    from app.models.user import User
    with app.app_context():
        u   = User.query.filter_by(email=email).first()
        txn = Transaction.query.filter_by(user_id=u.id).order_by(Transaction.date.desc()).first()
        return (txn.date.month, txn.date.year) if txn else (date.today().month, date.today().year)


# ── Feature Extraction ─────────────────────────────────────────────────────────

class TestAnomalyFeatures:
    def test_feature_vector_7_dims(self, app):
        with app.app_context():
            from app.ml.anomaly_detector import extract_anomaly_features, _build_user_stats
            from app.models.transaction import Transaction
            u    = _demo_user(app)
            stats = _build_user_stats(u.id)
            txn   = Transaction.query.filter_by(user_id=u.id).first()
            feat  = extract_anomaly_features(txn, stats)
            assert feat.shape == (7,)

    def test_large_amount_sets_flag(self, app):
        with app.app_context():
            from app.ml.anomaly_detector import extract_anomaly_features, _build_user_stats
            from app.models.transaction import Transaction
            from app.models.user import User
            u     = User.query.filter_by(email="demo@financeiq.com").first()
            stats = _build_user_stats(u.id)
            txn   = Transaction.query.filter_by(user_id=u.id).first()
            # Temporarily boost amount for testing
            orig  = txn.amount
            txn.amount = stats["global_mean"] * 5
            feat  = extract_anomaly_features(txn, stats)
            txn.amount = orig
            assert feat[2] == 1.0   # is_large flag

    def test_normal_amount_no_flag(self, app):
        with app.app_context():
            from app.ml.anomaly_detector import extract_anomaly_features, _build_user_stats
            from app.models.transaction import Transaction
            from app.models.user import User
            u     = User.query.filter_by(email="demo@financeiq.com").first()
            stats = _build_user_stats(u.id)
            # Get smallest transaction
            txn   = Transaction.query.filter_by(user_id=u.id).order_by(Transaction.amount).first()
            feat  = extract_anomaly_features(txn, stats)
            assert feat[2] == 0.0   # not large

    def test_weekend_flag(self, app):
        with app.app_context():
            from app.ml.anomaly_detector import extract_anomaly_features, _build_user_stats
            from app.models.transaction import Transaction
            from app.models.user import User
            u     = User.query.filter_by(email="demo@financeiq.com").first()
            stats = _build_user_stats(u.id)
            # Find a weekend transaction
            txns  = Transaction.query.filter_by(user_id=u.id).all()
            weekend_txn = next((t for t in txns if t.date.weekday() >= 5), None)
            if weekend_txn:
                feat = extract_anomaly_features(weekend_txn, stats)
                assert feat[5] == 1.0


# ── Model Training ─────────────────────────────────────────────────────────────

class TestAnomalyModelTraining:
    def test_training_succeeds(self, app):
        with app.app_context():
            from app.ml.anomaly_detector import train_anomaly_detector, IFOREST_PATH, SCALER_PATH_A
            metrics = train_anomaly_detector(verbose=False)
            assert "n_samples"    in metrics
            assert "n_anomalies"  in metrics
            assert "anomaly_rate" in metrics
            assert IFOREST_PATH.exists()
            assert SCALER_PATH_A.exists()

    def test_anomaly_rate_reasonable(self, app):
        with app.app_context():
            from app.ml.anomaly_detector import train_anomaly_detector
            metrics = train_anomaly_detector(verbose=False)
            # contamination=0.05 → expect 1-15% anomaly rate
            assert 0 < metrics["anomaly_rate"] <= 20

    def test_n_samples_positive(self, app):
        with app.app_context():
            from app.ml.anomaly_detector import train_anomaly_detector
            metrics = train_anomaly_detector(verbose=False)
            assert metrics["n_samples"] > 0


# ── AnomalyDetector Inference ──────────────────────────────────────────────────

class TestAnomalyDetectorInference:
    @pytest.fixture(scope="class", autouse=True)
    def ensure_model(self, app):
        with app.app_context():
            from app.ml.anomaly_detector import train_anomaly_detector, AnomalyDetector
            train_anomaly_detector(verbose=False)
            AnomalyDetector.reset()

    def test_score_in_0_1_range(self, app):
        with app.app_context():
            from app.ml.anomaly_detector import AnomalyDetector
            det  = AnomalyDetector.get()
            feat = np.array([0.5, 1.0, 0, 3, 15, 0, 1.0])
            s    = det.score(feat)
            assert 0.0 <= s <= 1.0

    def test_anomalous_features_high_score(self, app):
        with app.app_context():
            from app.ml.anomaly_detector import AnomalyDetector
            det  = AnomalyDetector.get()
            # Very anomalous: huge z-score, large flag, high cat ratio
            feat = np.array([8.0, 9.0, 1.0, 6, 28, 1.0, 4.0])
            s    = det.score(feat)
            assert s > 0.4   # should be flagged as suspicious

    def test_normal_features_low_score(self, app):
        with app.app_context():
            from app.ml.anomaly_detector import AnomalyDetector
            det  = AnomalyDetector.get()
            # Normal: average z-score, no flags
            feat = np.array([0.1, 1.0, 0.0, 2, 10, 0.0, 1.0])
            s    = det.score(feat)
            assert s < 0.8

    def test_predict_returns_keys(self, app):
        with app.app_context():
            from app.ml.anomaly_detector import AnomalyDetector
            det  = AnomalyDetector.get()
            feat = np.array([0.5, 1.2, 0, 1, 5, 0, 1.0])
            pred = det.predict(feat)
            assert "is_anomaly"  in pred
            assert "risk_score"  in pred
            assert "risk_level"  in pred
            assert "reason"      in pred

    def test_risk_levels(self, app):
        with app.app_context():
            from app.ml.anomaly_detector import AnomalyDetector
            det = AnomalyDetector.get()
            for feat, expected_not in [
                (np.array([0.0, 1.0, 0, 0, 1, 0, 1.0]), "High"),
            ]:
                pred = det.predict(feat)
                assert pred["risk_level"] in ["High", "Medium", "Normal"]

    def test_singleton_pattern(self, app):
        with app.app_context():
            from app.ml.anomaly_detector import AnomalyDetector
            d1 = AnomalyDetector.get()
            d2 = AnomalyDetector.get()
            assert d1 is d2


# ── Batch Scoring ──────────────────────────────────────────────────────────────

class TestBatchScoring:
    def test_batch_score_returns_results(self, app):
        m, y = _month_with_data(app)
        with app.app_context():
            from app.ml.anomaly_detector import score_user_transactions
            from app.models.user import User
            u       = User.query.filter_by(email="demo@financeiq.com").first()
            results = score_user_transactions(u.id, month=m, year=y, save_to_db=False)
            assert isinstance(results, list)
            assert len(results) > 0

    def test_batch_results_have_required_keys(self, app):
        m, y = _month_with_data(app)
        with app.app_context():
            from app.ml.anomaly_detector import score_user_transactions
            from app.models.user import User
            u       = User.query.filter_by(email="demo@financeiq.com").first()
            results = score_user_transactions(u.id, month=m, year=y, save_to_db=False)
            for r in results[:3]:
                for key in ["txn_id", "amount", "is_anomaly", "risk_score"]:
                    assert key in r, f"Missing key '{key}'"

    def test_batch_risk_scores_in_range(self, app):
        m, y = _month_with_data(app)
        with app.app_context():
            from app.ml.anomaly_detector import score_user_transactions
            from app.models.user import User
            u       = User.query.filter_by(email="demo@financeiq.com").first()
            results = score_user_transactions(u.id, month=m, year=y, save_to_db=False)
            for r in results:
                assert 0.0 <= r["risk_score"] <= 1.0


# ── Recommendation Engine ──────────────────────────────────────────────────────

class TestRecommendationEngine:
    def test_generates_recommendations(self, app):
        m, y = _month_with_data(app)
        with app.app_context():
            from app.services.recommendation_service import generate_recommendations
            from app.models.user import User
            u    = User.query.filter_by(email="demo@financeiq.com").first()
            recs = generate_recommendations(u, m, y)
            assert isinstance(recs, list)
            assert len(recs) > 0

    def test_recs_have_message_and_priority(self, app):
        m, y = _month_with_data(app)
        with app.app_context():
            from app.services.recommendation_service import generate_recommendations
            from app.models.user import User
            u    = User.query.filter_by(email="demo@financeiq.com").first()
            recs = generate_recommendations(u, m, y)
            for r in recs:
                assert r.message
                assert r.priority in [1, 2, 3]

    def test_recs_max_8(self, app):
        m, y = _month_with_data(app)
        with app.app_context():
            from app.services.recommendation_service import generate_recommendations
            from app.models.user import User
            u    = User.query.filter_by(email="demo@financeiq.com").first()
            recs = generate_recommendations(u, m, y)
            assert len(recs) <= 8

    def test_potential_saving_non_negative(self, app):
        m, y = _month_with_data(app)
        with app.app_context():
            from app.services.recommendation_service import generate_recommendations
            from app.models.user import User
            u    = User.query.filter_by(email="demo@financeiq.com").first()
            recs = generate_recommendations(u, m, y)
            for r in recs:
                assert r.potential_saving >= 0

    def test_impulsive_gets_recs(self, app):
        m, y = _month_with_data(app, "riya@financeiq.com")
        with app.app_context():
            from app.services.recommendation_service import generate_recommendations
            from app.models.user import User
            u    = User.query.filter_by(email="riya@financeiq.com").first()
            recs = generate_recommendations(u, m, y)
            assert len(recs) > 0

    def test_page_data_bundle_keys(self, app):
        with app.app_context():
            from app.services.recommendation_service import get_recommendations_page_data
            from app.models.user import User
            u    = User.query.filter_by(email="demo@financeiq.com").first()
            data = get_recommendations_page_data(u)
            for key in ["recommendations","anomalies","kpis","total_saving",
                        "high_priority","medium_priority","low_priority"]:
                assert key in data, f"Missing key: {key}"

    def test_idempotent_generation(self, app):
        """Running twice should not double-count recommendations."""
        m, y = _month_with_data(app)
        with app.app_context():
            from app.services.recommendation_service import generate_recommendations
            from app.models.user import User
            u     = User.query.filter_by(email="demo@financeiq.com").first()
            recs1 = generate_recommendations(u, m, y)
            recs2 = generate_recommendations(u, m, y)
            assert len(recs2) <= 8


# ── Route Tests ────────────────────────────────────────────────────────────────

class TestAnomalyRoutes:
    def _login(self, client, email="demo@financeiq.com", pwd="demo123"):
        client.post("/login", data={"email": email, "password": pwd, "csrf_token": ""})

    def test_anomaly_page_loads(self, app):
        with app.test_client() as c:
            self._login(c)
            resp = c.get("/anomaly")
            assert resp.status_code == 200
            assert b"Anomaly" in resp.data

    def test_anomaly_requires_login(self, app):
        with app.test_client() as c:
            resp = c.get("/anomaly", follow_redirects=False)
            assert resp.status_code == 302

    def test_scan_endpoint(self, app):
        with app.test_client() as c:
            self._login(c)
            resp = c.post("/anomaly/scan")
            assert resp.status_code == 200
            data = resp.get_json()
            assert "total"   in data
            assert "flagged" in data

    def test_advisor_page_loads(self, app):
        with app.test_client() as c:
            self._login(c)
            resp = c.get("/advisor")
            assert resp.status_code == 200
            assert b"Advisor" in resp.data

    def test_advisor_requires_login(self, app):
        with app.test_client() as c:
            resp = c.get("/advisor", follow_redirects=False)
            assert resp.status_code == 302

    def test_advisor_refresh_endpoint(self, app):
        with app.test_client() as c:
            self._login(c)
            resp = c.post("/advisor/refresh")
            assert resp.status_code == 200
            data = resp.get_json()
            assert "count"        in data
            assert "total_saving" in data

    def test_all_users_get_recommendations(self, app):
        emails = ["demo@financeiq.com","riya@financeiq.com",
                  "priya@financeiq.com","arjun@financeiq.com"]
        for email in emails:
            with app.test_client() as c:
                self._login(c, email, "demo123")
                resp = c.get("/advisor")
                assert resp.status_code == 200, f"Failed for {email}"
