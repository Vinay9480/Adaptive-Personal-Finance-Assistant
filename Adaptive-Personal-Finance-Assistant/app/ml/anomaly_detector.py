"""
Anomaly Detector
Algorithm: Isolation Forest (unsupervised)

Detects unusual transactions based on:
  - Amount (absolute and relative to user's category average)
  - Time-of-day pattern (late night / early morning spikes)
  - Category deviation (e.g. suddenly high shopping)
  - Transaction frequency spike (too many in one day)

Models:  models/anomaly_iforest.pkl  (per-user or global)
         models/anomaly_scaler.pkl

Risk score: 0.0 (normal) → 1.0 (highly anomalous)
"""

from __future__ import annotations

import joblib
import numpy as np
from datetime import date, datetime
from pathlib import Path
from typing import Optional

BASE_DIR      = Path(__file__).resolve().parent.parent.parent
MODELS_DIR    = BASE_DIR / "models"
IFOREST_PATH  = MODELS_DIR / "anomaly_iforest.pkl"
SCALER_PATH_A = MODELS_DIR / "anomaly_scaler.pkl"
MODELS_DIR.mkdir(parents=True, exist_ok=True)

# ── Feature Engineering ────────────────────────────────────────────────────────

def _build_user_stats(user_id: int) -> dict:
    """
    Compute per-user baseline statistics for anomaly scoring.
    Returns dict of category → (mean_amount, std_amount).
    """
    from sqlalchemy import func
    from app.extensions import db
    from app.models.transaction import Transaction
    from app.models.category import Category

    rows = (
        db.session.query(
            Category.name,
            func.avg(Transaction.amount).label("mean"),
            func.count(Transaction.id).label("cnt"),
        )
        .join(Category, Transaction.category_id == Category.id)
        .filter(Transaction.user_id == user_id)
        .group_by(Category.id)
        .all()
    )

    global_amounts = (
        db.session.query(Transaction.amount)
        .filter(Transaction.user_id == user_id)
        .all()
    )
    all_amounts = [r[0] for r in global_amounts]

    global_mean = float(np.mean(all_amounts)) if all_amounts else 500.0
    global_std  = float(np.std(all_amounts))  if len(all_amounts) > 1 else 200.0

    cat_stats = {r.name: {"mean": float(r.mean), "count": r.cnt} for r in rows}

    return {
        "cat_stats":   cat_stats,
        "global_mean": global_mean,
        "global_std":  global_std,
        "total_txns":  len(all_amounts),
    }


def extract_anomaly_features(txn, user_stats: dict) -> np.ndarray:
    """
    Build a 7-dim feature vector for a single transaction.

    Features:
      0  amount_zscore         — how many std devs above user's mean
      1  amount_cat_ratio      — amount / category mean (>3 = suspicious)
      2  is_large_amount       — binary: amount > 3× global mean
      3  day_of_week           — 0-6 (Mon-Sun), weekends spike
      4  day_of_month          — 1-31
      5  is_weekend            — binary
      6  cat_frequency_ratio   — how unusual is spending in this category
    """
    global_mean = user_stats["global_mean"]
    global_std  = user_stats["global_std"]  or 1.0
    cat_stats   = user_stats.get("cat_stats", {})

    amount      = txn.amount
    cat_name    = txn.category.name if txn.category else "Others"
    cat_mean    = cat_stats.get(cat_name, {}).get("mean", global_mean)

    amount_zscore    = (amount - global_mean) / global_std
    amount_cat_ratio = amount / cat_mean if cat_mean > 0 else 1.0
    is_large         = 1.0 if amount > 3 * global_mean else 0.0

    txn_date     = txn.date
    dow          = txn_date.weekday()   # 0=Mon, 6=Sun
    dom          = txn_date.day
    is_weekend   = 1.0 if dow >= 5 else 0.0

    # Category frequency: how many txns in this cat vs expected
    total_txns   = max(user_stats["total_txns"], 1)
    cat_count    = cat_stats.get(cat_name, {}).get("count", 0)
    cat_freq_ratio = (cat_count / total_txns) / (1 / 10)  # 10 cats expected

    return np.array([
        amount_zscore,
        min(amount_cat_ratio, 10.0),
        is_large,
        dow,
        dom,
        is_weekend,
        min(cat_freq_ratio, 5.0),
    ], dtype=float)


# ── Training ───────────────────────────────────────────────────────────────────

def train_anomaly_detector(verbose: bool = True) -> dict:
    """
    Train Isolation Forest on all transactions in the DB.
    Returns metrics dict.
    """
    from sklearn.ensemble import IsolationForest
    from sklearn.preprocessing import StandardScaler
    from app.models.transaction import Transaction
    from app.models.user import User

    users = User.query.filter(User.monthly_income > 0).all()
    all_features = []

    for user in users:
        stats = _build_user_stats(user.id)
        txns  = Transaction.query.filter_by(user_id=user.id).all()
        for txn in txns:
            feat = extract_anomaly_features(txn, stats)
            all_features.append(feat)

    if len(all_features) < 20:
        if verbose:
            print("  Insufficient data — using synthetic anomaly training data")
        all_features = _synthetic_anomaly_data()

    X = np.array(all_features)

    scaler   = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    iforest = IsolationForest(
        n_estimators=200,
        contamination=0.05,   # expect ~5% anomalies
        max_samples="auto",
        random_state=42,
        n_jobs=-1,
    )
    iforest.fit(X_scaled)

    joblib.dump({"iforest": iforest}, IFOREST_PATH)
    joblib.dump(scaler, SCALER_PATH_A)

    # Score the training data to find threshold
    scores = iforest.decision_function(X_scaled)
    flagged = (iforest.predict(X_scaled) == -1).sum()

    if verbose:
        print(f"  Trained on {len(all_features)} transactions")
        print(f"  Anomalies flagged: {flagged} ({flagged/len(all_features)*100:.1f}%)")
        print(f"  Score range: [{scores.min():.3f}, {scores.max():.3f}]")

    return {
        "n_samples":    len(all_features),
        "n_anomalies":  int(flagged),
        "anomaly_rate": round(flagged / len(all_features) * 100, 1),
    }


def _synthetic_anomaly_data() -> list[np.ndarray]:
    """Synthetic feature vectors for training when real data is sparse."""
    rng = np.random.RandomState(42)
    normal = [
        np.array([rng.uniform(-1, 1), rng.uniform(0.5, 1.5), 0,
                  rng.randint(0, 7), rng.randint(1, 28), 0, rng.uniform(0.8, 1.2)])
        for _ in range(500)
    ]
    anomalies = [
        np.array([rng.uniform(3, 8), rng.uniform(4, 10), 1,
                  rng.randint(0, 7), rng.randint(1, 28), rng.randint(0, 2), rng.uniform(2, 5)])
        for _ in range(30)
    ]
    return normal + anomalies


# ── Inference ──────────────────────────────────────────────────────────────────

class AnomalyDetector:
    """Singleton wrapper around trained Isolation Forest."""

    _instance: Optional["AnomalyDetector"] = None

    def __init__(self):
        bundle        = joblib.load(IFOREST_PATH)
        self._iforest = bundle["iforest"]
        self._scaler  = joblib.load(SCALER_PATH_A)

    @classmethod
    def get(cls) -> "AnomalyDetector":
        if cls._instance is None:
            if not IFOREST_PATH.exists() or not SCALER_PATH_A.exists():
                raise FileNotFoundError("Anomaly model not found.")
            cls._instance = cls()
        return cls._instance

    @classmethod
    def reset(cls):
        cls._instance = None

    def score(self, features: np.ndarray) -> float:
        """
        Return risk score 0.0 (normal) → 1.0 (highly anomalous).
        Isolation Forest decision_function: more negative = more anomalous.
        We invert and normalise to [0, 1].
        """
        X_scaled = self._scaler.transform(features.reshape(1, -1))
        raw_score = float(self._iforest.decision_function(X_scaled)[0])
        # raw_score: typically [-0.5, 0.5]; negative = anomalous
        risk = max(0.0, min(1.0, (-raw_score + 0.5)))
        return round(risk, 4)

    def predict(self, features: np.ndarray) -> dict:
        """
        Full prediction including risk score, label, and reason.
        """
        risk_score = self.score(features)
        is_anomaly = risk_score >= 0.55

        # Identify the dominant anomaly signal
        reason = _build_reason(features, risk_score)

        return {
            "is_anomaly": is_anomaly,
            "risk_score": risk_score,
            "risk_level": "High" if risk_score >= 0.75 else ("Medium" if risk_score >= 0.55 else "Normal"),
            "reason":     reason,
        }


def _build_reason(features: np.ndarray, risk_score: float) -> str:
    """Generate a human-readable explanation for the anomaly flag."""
    amount_z   = features[0]
    cat_ratio  = features[1]
    is_large   = features[2]
    dow        = int(features[3])
    is_weekend = features[5]

    reasons = []
    if amount_z > 2:
        reasons.append(f"amount is {amount_z:.1f}× above your usual spending")
    if cat_ratio > 3:
        reasons.append(f"amount is {cat_ratio:.1f}× above your category average")
    if is_large:
        reasons.append("unusually large transaction")
    if is_weekend and amount_z > 1:
        days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        reasons.append(f"high spend on {days[dow]}")

    if not reasons:
        reasons.append("statistical outlier in your spending pattern")

    return "; ".join(reasons[:2]).capitalize() + "."


def train_if_models_missing(verbose: bool = False) -> bool:
    if IFOREST_PATH.exists() and SCALER_PATH_A.exists():
        return False
    if verbose:
        print("🤖 Auto-training anomaly detector...")
    train_anomaly_detector(verbose=verbose)
    return True


# ── Batch Scoring ──────────────────────────────────────────────────────────────

def score_user_transactions(user_id: int, month: int = None, year: int = None,
                             save_to_db: bool = True) -> list[dict]:
    """
    Score all (or month-filtered) transactions for a user.
    Optionally persist results to anomaly_logs table.
    Returns list of result dicts.
    """
    from sqlalchemy import extract
    from app.extensions import db
    from app.models.transaction import Transaction
    from app.models.anomaly import AnomalyLog

    # Ensure model exists
    if not IFOREST_PATH.exists():
        train_anomaly_detector(verbose=False)
        AnomalyDetector.reset()

    detector   = AnomalyDetector.get()
    user_stats = _build_user_stats(user_id)

    q = Transaction.query.filter_by(user_id=user_id)
    if month and year:
        q = q.filter(
            extract("month", Transaction.date) == month,
            extract("year",  Transaction.date) == year,
        )

    txns    = q.all()
    results = []

    for txn in txns:
        features = extract_anomaly_features(txn, user_stats)
        pred     = detector.predict(features)

        if save_to_db and pred["is_anomaly"]:
            # Upsert anomaly log
            existing = AnomalyLog.query.filter_by(
                user_id=user_id, transaction_id=txn.id
            ).first()
            if not existing:
                db.session.add(AnomalyLog(
                    user_id=user_id,
                    transaction_id=txn.id,
                    risk_score=pred["risk_score"],
                    reason=pred["reason"],
                ))

        txn.is_anomaly    = pred["is_anomaly"]
        txn.anomaly_score = pred["risk_score"]

        results.append({
            "txn_id":     txn.id,
            "merchant":   txn.merchant,
            "amount":     txn.amount,
            "date":       txn.date.isoformat(),
            **pred,
        })

    if save_to_db:
        db.session.commit()

    return results
