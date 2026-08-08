"""
Classifier Service — Flask integration layer for the NLP classifier.

Provides:
  classify_transaction(description, merchant)   → category + confidence
  classify_batch(transactions)                  → list of results
  get_category_obj(category_name)               → SQLAlchemy Category row
  auto_categorize_transaction(txn)              → updates txn.category_id in-place
"""

from __future__ import annotations
from typing import Optional


def classify_transaction(description: str, merchant: str = "") -> dict:
    """
    Classify a single transaction using the NLP model.
    Falls back to merchant dictionary lookup if confidence is low.

    Returns:
        {
            "category":    "Food",
            "confidence":  0.91,
            "source":      "ml_model" | "merchant_dict" | "default",
            "top3":        [...]
        }
    """
    # 1. Try merchant dictionary first (exact match → 100% confidence)
    from app.models.category import MerchantDictionary, Category
    if merchant:
        merchant_row = MerchantDictionary.query.filter_by(merchant_name=merchant).first()
        if merchant_row and merchant_row.category:
            return {
                "category":   merchant_row.category.name,
                "confidence": 1.0,
                "source":     "merchant_dict",
                "top3":       [{"category": merchant_row.category.name, "confidence": 1.0}],
            }

    # 2. ML Model (only trust if confidence ≥ threshold)
    ML_CONFIDENCE_THRESHOLD = 0.45
    try:
        from app.ml.classifier import ExpenseClassifier
        clf    = ExpenseClassifier.get()
        result = clf.predict(description, merchant)
        if result["confidence"] >= ML_CONFIDENCE_THRESHOLD:
            result["source"] = "ml_model"
            return result
        # Low confidence — fall through to keyword fallback
    except FileNotFoundError:
        pass

    # 3. Keyword fallback
    text_lower = (description + " " + merchant).lower()
    keyword_map = {
        "Food":          ["food", "restaurant", "pizza", "burger", "zomato", "swiggy", "cafe"],
        "Groceries":     ["grocery", "vegetables", "milk", "bigbasket", "blinkit", "dmart"],
        "Transport":     ["cab", "taxi", "uber", "ola", "bus", "train", "metro", "fuel", "petrol"],
        "Bills":         ["bill", "recharge", "electricity", "internet", "airtel", "jio"],
        "Shopping":      ["amazon", "flipkart", "myntra", "clothes", "shoes"],
        "Entertainment": ["netflix", "movie", "cinema", "bookmyshow", "spotify"],
        "Healthcare":    ["medicine", "pharmacy", "doctor", "hospital", "apollo"],
        "Education":     ["course", "udemy", "coursera", "fees", "learning"],
        "Travel":        ["flight", "hotel", "trip", "oyo", "makemytrip"],
    }
    for cat, kws in keyword_map.items():
        if any(kw in text_lower for kw in kws):
            return {"category": cat, "confidence": 0.6, "source": "keyword_fallback",
                    "top3": [{"category": cat, "confidence": 0.6}]}

    return {"category": "Others", "confidence": 0.5, "source": "default",
            "top3": [{"category": "Others", "confidence": 0.5}]}


def classify_batch(transactions: list[dict]) -> list[dict]:
    """
    Classify a batch of transactions.
    transactions: [{"description": "...", "merchant": "..."}, ...]
    Returns list of classification dicts.
    """
    return [classify_transaction(t.get("description", ""), t.get("merchant", ""))
            for t in transactions]


def get_category_obj(category_name: str):
    """Return the Category ORM object for a given category name, or None."""
    from app.models.category import Category
    return Category.query.filter_by(name=category_name).first()


def auto_categorize_transaction(txn) -> bool:
    """
    Classify and set txn.category_id if not already set.
    Returns True if category was updated, False if already categorized.
    """
    if txn.category_id:
        return False

    result = classify_transaction(txn.description or "", txn.merchant or "")
    cat    = get_category_obj(result["category"])
    if cat:
        txn.category_id = cat.id
        return True
    return False
