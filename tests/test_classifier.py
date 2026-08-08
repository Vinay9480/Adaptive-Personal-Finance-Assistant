"""
NLP Expense Classifier Tests — Phase 3.
Run: pytest tests/test_classifier.py -v
"""

import pytest
from pathlib import Path

# ── Fixtures ───────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def clf():
    """Load trained classifier — train if missing."""
    from app.ml.classifier import ExpenseClassifier, MODEL_PATH, ENCODER_PATH, train, DATA_PATH
    if not MODEL_PATH.exists() or not ENCODER_PATH.exists():
        train(verbose=False)
    ExpenseClassifier.reset()
    return ExpenseClassifier.get()


# ── Preprocessing ──────────────────────────────────────────────────────────────

class TestPreprocessing:
    def test_lowercase(self):
        from app.ml.classifier import preprocess
        assert preprocess("ZOMATO") == "zomato"

    def test_removes_numbers(self):
        from app.ml.classifier import preprocess
        result = preprocess("Rs 850 debit")
        assert "850" not in result

    def test_removes_stop_words(self):
        from app.ml.classifier import preprocess
        result = preprocess("payment at the restaurant")
        assert "the" not in result
        assert "at" not in result

    def test_empty_string(self):
        from app.ml.classifier import preprocess
        assert preprocess("") == ""

    def test_none_input(self):
        from app.ml.classifier import preprocess
        assert preprocess(None) == ""

    def test_build_feature_text_boosts_merchant(self):
        from app.ml.classifier import build_feature_text
        result = build_feature_text("food order", "Zomato")
        # Merchant repeated 3x
        assert result.count("zomato") == 3


# ── Classifier Accuracy (Known Merchants) ─────────────────────────────────────

class TestKnownMerchants:
    """These merchants appear in training data — classifier must get them right."""

    CASES = [
        ("Zomato order",         "Zomato",         "Food"),
        ("Swiggy delivery",      "Swiggy",          "Food"),
        ("BigBasket groceries",  "BigBasket",       "Groceries"),
        ("Ola cab",              "Ola",             "Transport"),
        ("Uber ride",            "Uber",            "Transport"),
        ("BESCOM electricity",   "BESCOM",          "Bills"),
        ("Airtel recharge",      "Airtel",          "Bills"),
        ("Amazon purchase",      "Amazon",          "Shopping"),
        ("Flipkart order",       "Flipkart",        "Shopping"),
        ("Netflix subscription", "Netflix",         "Entertainment"),
        ("BookMyShow movie",     "BookMyShow",      "Entertainment"),
        ("Apollo Pharmacy",      "Apollo Pharmacy", "Healthcare"),
        ("Udemy course",         "Udemy",           "Education"),
        ("MakeMyTrip hotel",     "MakeMyTrip",      "Travel"),
        ("IndiGo flight",        "IndiGo",          "Travel"),
    ]

    @pytest.mark.parametrize("description,merchant,expected_cat", CASES)
    def test_known_merchant(self, clf, description, merchant, expected_cat):
        result = clf.predict(description, merchant)
        assert result["category"] == expected_cat, (
            f"Expected '{expected_cat}' for '{merchant}' "
            f"but got '{result['category']}' (confidence={result['confidence']:.2f})"
        )

    def test_confidence_high_for_known(self, clf):
        result = clf.predict("Zomato food order", "Zomato")
        assert result["confidence"] >= 0.80, "Confidence too low for known merchant"


# ── Keyword-Based Classification ───────────────────────────────────────────────

class TestKeywordClassification:
    """Unknown merchants but clear keyword signals — tested via service layer (uses fallback)."""

    @pytest.fixture(scope="class")
    def app(self):
        from app import create_app
        flask_app = create_app("testing")
        with flask_app.app_context():
            from app.services.seed_service import run_all_seeds
            run_all_seeds(verbose=False)
        yield flask_app

    CASES = [
        ("restaurant dinner with family",   "",            "Food"),
        ("cab ride to office",              "local cab",   "Transport"),
        ("electricity bill payment",        "MSEB",        "Bills"),
        ("online shopping clothes",         "local shop",  "Shopping"),
        ("movie ticket purchase",           "cinema",      "Entertainment"),
        ("doctor consultation fee",         "City Clinic", "Healthcare"),
    ]

    @pytest.mark.parametrize("description,merchant,expected_cat", CASES)
    def test_keyword_category(self, app, description, merchant, expected_cat):
        with app.app_context():
            from app.services.classifier_service import classify_transaction
            result = classify_transaction(description, merchant)
            assert result["category"] == expected_cat, (
                f"'{description}' → got '{result['category']}' "
                f"(source={result.get('source')}), expected '{expected_cat}'"
            )


# ── Prediction Output Structure ────────────────────────────────────────────────

class TestPredictionStructure:
    def test_returns_dict(self, clf):
        result = clf.predict("Zomato food", "Zomato")
        assert isinstance(result, dict)

    def test_has_required_keys(self, clf):
        result = clf.predict("Amazon order", "Amazon")
        assert "category"   in result
        assert "confidence" in result
        assert "top3"       in result

    def test_confidence_between_0_and_1(self, clf):
        result = clf.predict("Netflix", "Netflix")
        assert 0.0 <= result["confidence"] <= 1.0

    def test_top3_has_three_items(self, clf):
        result = clf.predict("Zomato food order", "Zomato")
        assert len(result["top3"]) == 3

    def test_top3_sorted_by_confidence(self, clf):
        result = clf.predict("BigBasket groceries", "BigBasket")
        confs = [item["confidence"] for item in result["top3"]]
        assert confs == sorted(confs, reverse=True)

    def test_top1_matches_category(self, clf):
        result = clf.predict("Ola cab ride", "Ola")
        assert result["top3"][0]["category"] == result["category"]

    def test_classes_property(self, clf):
        classes = clf.classes
        assert len(classes) == 10
        assert "Food" in classes
        assert "Transport" in classes


# ── Batch Prediction ───────────────────────────────────────────────────────────

class TestBatchPrediction:
    def test_batch_returns_correct_count(self, clf):
        txns = [
            {"description": "Zomato food", "merchant": "Zomato"},
            {"description": "Ola cab",     "merchant": "Ola"},
            {"description": "Netflix sub", "merchant": "Netflix"},
        ]
        results = clf.predict_batch(txns)
        assert len(results) == 3

    def test_batch_correct_categories(self, clf):
        txns = [
            {"description": "Zomato food", "merchant": "Zomato"},
            {"description": "Ola cab",     "merchant": "Ola"},
            {"description": "Netflix sub", "merchant": "Netflix"},
        ]
        results = clf.predict_batch(txns)
        assert results[0]["category"] == "Food"
        assert results[1]["category"] == "Transport"
        assert results[2]["category"] == "Entertainment"

    def test_empty_batch(self, clf):
        results = clf.predict_batch([])
        assert results == []


# ── Edge Cases ─────────────────────────────────────────────────────────────────

class TestEdgeCases:
    def test_empty_inputs(self, clf):
        result = clf.predict("", "")
        assert "category" in result

    def test_numeric_only_description(self, clf):
        result = clf.predict("12345 67890", "")
        assert "category" in result

    def test_special_characters(self, clf):
        result = clf.predict("!@#$%^&*()", "")
        assert "category" in result

    def test_very_long_description(self, clf):
        long_text = "food restaurant dinner " * 50
        result = clf.predict(long_text, "Zomato")
        assert result["category"] == "Food"

    def test_mixed_case_merchant(self, clf):
        result = clf.predict("order", "ZOMATO")
        assert result["category"] == "Food"

    def test_singleton_pattern(self, clf):
        from app.ml.classifier import ExpenseClassifier
        clf2 = ExpenseClassifier.get()
        assert clf is clf2  # same instance


# ── Classifier Service (Flask Integration) ────────────────────────────────────

class TestClassifierService:
    @pytest.fixture(scope="class")
    def app(self):
        from app import create_app
        flask_app = create_app("testing")
        with flask_app.app_context():
            from app.services.seed_service import run_all_seeds
            run_all_seeds(verbose=False)
        yield flask_app

    def test_classify_via_merchant_dict(self, app):
        with app.app_context():
            from app.services.classifier_service import classify_transaction
            result = classify_transaction("order", "Zomato")
            assert result["category"] == "Food"
            assert result["source"] == "merchant_dict"
            assert result["confidence"] == 1.0

    def test_classify_via_ml_model(self, app):
        with app.app_context():
            from app.services.classifier_service import classify_transaction
            # Use an unknown merchant (not in merchant dict) but clear description
            result = classify_transaction("electricity bill payment", "MSEB Board")
            assert result["category"] == "Bills"

    def test_get_category_obj(self, app):
        with app.app_context():
            from app.services.classifier_service import get_category_obj
            cat = get_category_obj("Food")
            assert cat is not None
            assert cat.name == "Food"

    def test_get_category_obj_unknown(self, app):
        with app.app_context():
            from app.services.classifier_service import get_category_obj
            cat = get_category_obj("FakeCategory")
            assert cat is None

    def test_auto_categorize_uncategorized(self, app):
        with app.app_context():
            from app.services.classifier_service import auto_categorize_transaction
            from app.models.transaction import Transaction
            from datetime import date
            txn = Transaction(
                user_id=1, date=date.today(), amount=500,
                merchant="Zomato", description="food order",
                source="manual",
            )
            changed = auto_categorize_transaction(txn)
            assert changed is True
            assert txn.category_id is not None

    def test_auto_categorize_already_set(self, app):
        with app.app_context():
            from app.services.classifier_service import auto_categorize_transaction
            from app.models.transaction import Transaction
            from datetime import date
            txn = Transaction(
                user_id=1, date=date.today(), amount=200,
                merchant="Zomato", description="food",
                category_id=1, source="manual",
            )
            changed = auto_categorize_transaction(txn)
            assert changed is False


# ── AJAX Route Tests ───────────────────────────────────────────────────────────

class TestClassifyAjaxRoute:
    @pytest.fixture(scope="class")
    def app(self):
        from app import create_app
        flask_app = create_app("testing")
        with flask_app.app_context():
            from app.services.seed_service import run_all_seeds
            run_all_seeds(verbose=False)
        yield flask_app

    def _login(self, client, app):
        client.post("/login", data={
            "email": "demo@financeiq.com",
            "password": "demo123",
            "csrf_token": "",
        })

    def test_classify_ajax_requires_login(self, app):
        with app.test_client() as c:
            resp = c.post("/transactions/classify-ajax",
                          json={"description": "food", "merchant": "Zomato"})
            assert resp.status_code == 302

    def test_classify_ajax_returns_json(self, app):
        with app.test_client() as c:
            self._login(c, app)
            resp = c.post("/transactions/classify-ajax",
                          json={"description": "Zomato food order", "merchant": "Zomato"})
            assert resp.status_code == 200
            data = resp.get_json()
            assert "category"    in data
            assert "confidence"  in data
            assert "category_id" in data

    def test_classify_ajax_food(self, app):
        with app.test_client() as c:
            self._login(c, app)
            resp = c.post("/transactions/classify-ajax",
                          json={"description": "food delivery", "merchant": "Zomato"})
            data = resp.get_json()
            assert data["category"] == "Food"

    def test_classify_ajax_transport(self, app):
        with app.test_client() as c:
            self._login(c, app)
            resp = c.post("/transactions/classify-ajax",
                          json={"description": "cab ride", "merchant": "Ola"})
            data = resp.get_json()
            assert data["category"] == "Transport"


# ── Overall Accuracy Benchmark ────────────────────────────────────────────────

class TestOverallAccuracy:
    """Quick accuracy benchmark on a held-out mini test set."""

    BENCHMARK = [
        ("Zomato food",          "Zomato",          "Food"),
        ("Swiggy delivery",      "Swiggy",           "Food"),
        ("BigBasket order",      "BigBasket",        "Groceries"),
        ("D-Mart groceries",     "D-Mart",           "Groceries"),
        ("Ola cab",              "Ola",              "Transport"),
        ("IRCTC train ticket",   "IRCTC",            "Transport"),
        ("BESCOM bill",          "BESCOM",           "Bills"),
        ("Jio recharge",         "Jio",              "Bills"),
        ("Amazon shopping",      "Amazon",           "Shopping"),
        ("Myntra clothes",       "Myntra",           "Shopping"),
        ("Netflix OTT",          "Netflix",          "Entertainment"),
        ("BookMyShow movie",     "BookMyShow",       "Entertainment"),
        ("Apollo medicine",      "Apollo Pharmacy",  "Healthcare"),
        ("Practo doctor",        "Practo",           "Healthcare"),
        ("Udemy course",         "Udemy",            "Education"),
        ("BYJU'S learning",      "BYJU'S",           "Education"),
        ("MakeMyTrip flight",    "MakeMyTrip",       "Travel"),
        ("OYO hotel booking",    "OYO Rooms",        "Travel"),
        ("ATM withdrawal",       "ATM Withdrawal",   "Others"),
        ("Google Pay transfer",  "Google Pay",       "Others"),
    ]

    def test_accuracy_above_threshold(self, clf):
        correct = 0
        for desc, merchant, expected in self.BENCHMARK:
            result = clf.predict(desc, merchant)
            if result["category"] == expected:
                correct += 1
        accuracy = correct / len(self.BENCHMARK)
        print(f"\n  Benchmark accuracy: {accuracy*100:.0f}% ({correct}/{len(self.BENCHMARK)})")
        assert accuracy >= 0.90, f"Accuracy {accuracy:.2%} below 90% threshold"
