"""
Expense Category Classifier
Algorithm: TF-IDF Vectorizer + Logistic Regression (multi-class)

Features used for classification:
  - Transaction description / merchant name
  - Combined text: description + merchant (boosted)
  
Training data: data/synthetic/transactions.csv (~14k rows, 10 classes)
Model output:  models/classifier.pkl  (pipeline object)
               models/label_encoder.pkl

Accuracy target: ≥ 88% on held-out test set
"""

from __future__ import annotations

import re
import os
import joblib
import numpy as np
import pandas as pd
from pathlib import Path
from typing import Optional

from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import LabelEncoder
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.metrics import classification_report, accuracy_score

# ── Paths ──────────────────────────────────────────────────────────────────────

BASE_DIR     = Path(__file__).resolve().parent.parent.parent
DATA_PATH    = BASE_DIR / "data" / "synthetic" / "transactions.csv"
MODELS_DIR   = BASE_DIR / "models"
MODEL_PATH   = MODELS_DIR / "classifier.pkl"
ENCODER_PATH = MODELS_DIR / "label_encoder.pkl"

MODELS_DIR.mkdir(parents=True, exist_ok=True)

# ── Text Preprocessing ─────────────────────────────────────────────────────────

_STOP_WORDS = {
    "a", "an", "the", "at", "in", "on", "of", "to", "for", "by", "with",
    "from", "is", "was", "are", "been", "be", "your", "my", "this", "that",
    "and", "or", "not", "no", "rs", "inr", "amount", "debit", "credit",
    "payment", "paid", "pay", "acno", "ac", "avl", "bal", "balance", "xx",
    "alert", "bank", "account",
}


def preprocess(text: str) -> str:
    """
    Normalise raw transaction text for TF-IDF.
    Steps: lowercase → remove digits/punctuation → collapse whitespace → stop-word filter
    """
    if not isinstance(text, str):
        return ""
    text = text.lower()
    text = re.sub(r"\b\d+(\.\d+)?\b", " ", text)   # remove bare numbers
    text = re.sub(r"[^a-z\s']", " ", text)           # keep letters and apostrophes
    text = re.sub(r"\s+", " ", text).strip()
    tokens = [t for t in text.split() if t not in _STOP_WORDS and len(t) > 1]
    return " ".join(tokens)


def build_feature_text(description: str, merchant: str) -> str:
    """
    Combine description + merchant.
    Merchant is repeated 3× to give it higher TF-IDF weight
    (merchant name is the strongest categorisation signal).
    """
    merchant_clean = preprocess(merchant)
    desc_clean     = preprocess(description)
    # Repeat merchant so it gets higher weight in TF-IDF
    return f"{merchant_clean} {merchant_clean} {merchant_clean} {desc_clean}".strip()


# ── Training ───────────────────────────────────────────────────────────────────

def train(data_path: Path = DATA_PATH, verbose: bool = True) -> dict:
    """
    Train TF-IDF + Logistic Regression pipeline on the synthetic dataset.
    Saves model to models/classifier.pkl and label encoder to models/label_encoder.pkl.
    Returns a metrics dict.
    """
    if verbose:
        print("📊 Loading dataset...")
    df = pd.read_csv(data_path)

    # Build combined feature text
    df["feature_text"] = df.apply(
        lambda r: build_feature_text(str(r["description"]), str(r["merchant"])), axis=1
    )

    X = df["feature_text"].values
    y = df["category"].values

    # Encode labels
    le = LabelEncoder()
    y_enc = le.fit_transform(y)

    # Train/test split (stratified)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y_enc, test_size=0.2, random_state=42, stratify=y_enc
    )

    if verbose:
        print(f"  Train: {len(X_train):,} | Test: {len(X_test):,}")
        print(f"  Classes: {list(le.classes_)}")

    # Build sklearn Pipeline
    pipeline = Pipeline([
        ("tfidf", TfidfVectorizer(
            ngram_range=(1, 2),          # unigrams + bigrams
            max_features=12000,
            min_df=2,
            sublinear_tf=True,           # log TF scaling
            analyzer="word",
        )),
        ("clf", LogisticRegression(
            C=5.0,
            max_iter=500,
            class_weight="balanced",
            solver="lbfgs",
            random_state=42,
        )),
    ])

    if verbose:
        print("🏋️  Training TF-IDF + Logistic Regression...")
    pipeline.fit(X_train, y_train)

    # Evaluate
    y_pred = pipeline.predict(X_test)
    acc    = accuracy_score(y_test, y_pred)
    report = classification_report(y_test, y_pred, target_names=le.classes_, output_dict=True)

    # 5-fold CV score on training set
    cv_scores = cross_val_score(pipeline, X_train, y_train, cv=5, scoring="accuracy")

    if verbose:
        print(f"\n✅ Test accuracy:  {acc:.4f} ({acc*100:.1f}%)")
        print(f"   CV mean:       {cv_scores.mean():.4f} ± {cv_scores.std():.4f}")
        print(f"\nPer-class report:")
        for cat in le.classes_:
            r = report[cat]
            print(f"  {cat:<15} precision={r['precision']:.2f}  recall={r['recall']:.2f}  f1={r['f1-score']:.2f}")

    # Save
    joblib.dump(pipeline, MODEL_PATH)
    joblib.dump(le, ENCODER_PATH)
    if verbose:
        print(f"\n💾 Saved: {MODEL_PATH}")
        print(f"💾 Saved: {ENCODER_PATH}")

    return {
        "accuracy":    round(acc, 4),
        "cv_mean":     round(float(cv_scores.mean()), 4),
        "cv_std":      round(float(cv_scores.std()), 4),
        "n_train":     len(X_train),
        "n_test":      len(X_test),
        "classes":     list(le.classes_),
        "per_class":   {
            cat: {
                "precision": round(report[cat]["precision"], 3),
                "recall":    round(report[cat]["recall"], 3),
                "f1":        round(report[cat]["f1-score"], 3),
            }
            for cat in le.classes_
        },
    }


# ── Inference ──────────────────────────────────────────────────────────────────

class ExpenseClassifier:
    """
    Singleton wrapper around the trained TF-IDF + LR pipeline.
    Call ExpenseClassifier.get() to get the shared instance.
    """

    _instance: Optional["ExpenseClassifier"] = None
    _pipeline = None
    _encoder  = None

    def __init__(self):
        self._pipeline = joblib.load(MODEL_PATH)
        self._encoder  = joblib.load(ENCODER_PATH)

    @classmethod
    def get(cls) -> "ExpenseClassifier":
        """Return (and lazy-load) the singleton classifier instance."""
        if cls._instance is None:
            if not MODEL_PATH.exists() or not ENCODER_PATH.exists():
                raise FileNotFoundError(
                    "Classifier models not found. Run: python app/ml/train.py"
                )
            cls._instance = cls()
        return cls._instance

    @classmethod
    def reset(cls):
        """Force reload on next get() call — useful after retraining."""
        cls._instance = None

    def predict(self, description: str, merchant: str = "") -> dict:
        """
        Classify a single transaction.

        Returns:
            {
                "category":    "Food",
                "confidence":  0.91,
                "top3": [
                    {"category": "Food",          "confidence": 0.91},
                    {"category": "Groceries",     "confidence": 0.05},
                    {"category": "Entertainment", "confidence": 0.02},
                ]
            }
        """
        feature_text = build_feature_text(description, merchant)
        proba = self._pipeline.predict_proba([feature_text])[0]

        # top-3 predictions
        top3_idx = np.argsort(proba)[::-1][:3]
        top3 = [
            {"category": self._encoder.classes_[i], "confidence": round(float(proba[i]), 4)}
            for i in top3_idx
        ]

        return {
            "category":   top3[0]["category"],
            "confidence": top3[0]["confidence"],
            "top3":       top3,
        }

    def predict_batch(self, texts: list[dict]) -> list[dict]:
        """
        Classify multiple transactions.
        texts: [{"description": "...", "merchant": "..."}, ...]
        Returns list of prediction dicts.
        """
        if not texts:
            return []
        features = [build_feature_text(t.get("description", ""), t.get("merchant", "")) for t in texts]
        probas   = self._pipeline.predict_proba(features)

        results = []
        for proba in probas:
            top_idx = np.argmax(proba)
            results.append({
                "category":   self._encoder.classes_[top_idx],
                "confidence": round(float(proba[top_idx]), 4),
            })
        return results

    @property
    def classes(self) -> list[str]:
        """Return list of all category class names."""
        return list(self._encoder.classes_)


def train_if_models_missing(verbose: bool = False) -> bool:
    """
    Auto-train if model files are absent.
    Called from run.py on startup so a fresh clone works without manual steps.
    Returns True if training was triggered, False if models already existed.
    """
    if MODEL_PATH.exists() and ENCODER_PATH.exists():
        return False
    if not DATA_PATH.exists():
        if verbose:
            print("⚠  Dataset not found. Generating...")
        import subprocess, sys
        subprocess.run([sys.executable, str(DATA_PATH.parent / "generate_dataset.py")], check=True)
    if verbose:
        print("🤖 Auto-training NLP classifier (first run)...")
    train(verbose=verbose)
    return True
