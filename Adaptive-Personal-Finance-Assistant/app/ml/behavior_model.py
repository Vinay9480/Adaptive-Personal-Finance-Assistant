"""
Spending Behavior Model
Algorithms:
  1. KMeans Clustering (k=4) — classifies user into spending personality
  2. Weighted Rule Engine    — computes 0-100 Financial Health Score

Personality Types:
  Saver     — low expense ratio, high savings, low impulse
  Balanced  — moderate across all metrics
  Impulsive — high txn frequency, high non-essential, low avg amount
  Luxury    — high avg amount, high non-essential, low txn frequency

Feature Vector (per user per month):
  [expense_ratio, savings_rate, avg_txn_amount, txn_frequency,
   non_essential_pct, essential_pct, food_pct, shopping_pct,
   entertainment_pct, transport_pct]

Training: fit on all demo users' monthly data (from DB)
Models:   models/behavior_kmeans.pkl, models/behavior_scaler.pkl
"""

from __future__ import annotations

import joblib
import numpy as np
from pathlib import Path
from typing import Optional

BASE_DIR     = Path(__file__).resolve().parent.parent.parent
MODELS_DIR   = BASE_DIR / "models"
KMEANS_PATH  = MODELS_DIR / "behavior_kmeans.pkl"
SCALER_PATH  = MODELS_DIR / "behavior_scaler.pkl"
MODELS_DIR.mkdir(parents=True, exist_ok=True)

# ── Personality label mapping (cluster index → name) ──────────────────────────
# We assign labels after fitting by inspecting cluster centroids.
# This mapping is set during training and stored alongside the model.
PERSONALITY_LABELS = ["Balanced", "Impulsive", "Luxury", "Saver"]

# ── Feature Engineering ────────────────────────────────────────────────────────

def extract_user_features(user_id: int, month: int, year: int,
                          monthly_income: float) -> Optional[np.ndarray]:
    """
    Build a 10-dim feature vector for one user-month.
    Returns None if insufficient data (< 5 transactions).
    """
    from sqlalchemy import func, extract as sa_extract
    from app.extensions import db
    from app.models.transaction import Transaction
    from app.models.category import Category

    txns = (
        Transaction.query
        .filter_by(user_id=user_id)
        .filter(
            sa_extract("month", Transaction.date) == month,
            sa_extract("year",  Transaction.date) == year,
        )
        .all()
    )

    if len(txns) < 5:
        return None

    amounts      = [t.amount for t in txns]
    total_spend  = sum(amounts)
    avg_amount   = total_spend / len(txns)
    txn_freq     = len(txns)

    # Category breakdown
    cat_spend: dict[str, float] = {}
    essential_spend    = 0.0
    non_essential_spend = 0.0

    for t in txns:
        cat_name = t.category.name if t.category else "Others"
        cat_spend[cat_name] = cat_spend.get(cat_name, 0) + t.amount
        if t.category and t.category.is_essential:
            essential_spend += t.amount
        else:
            non_essential_spend += t.amount

    def pct(cat):
        return (cat_spend.get(cat, 0) / total_spend * 100) if total_spend else 0

    income        = monthly_income if monthly_income > 0 else total_spend * 1.5
    expense_ratio = min(total_spend / income * 100, 150) if income else 100
    savings_rate  = max(0, 100 - expense_ratio)

    features = np.array([
        expense_ratio,                                            # 0
        savings_rate,                                             # 1
        min(avg_amount, 5000),                                    # 2 capped
        min(txn_freq, 100),                                       # 3 capped
        (non_essential_spend / total_spend * 100) if total_spend else 0,  # 4
        (essential_spend     / total_spend * 100) if total_spend else 0,  # 5
        pct("Food"),                                              # 6
        pct("Shopping"),                                          # 7
        pct("Entertainment"),                                     # 8
        pct("Transport"),                                         # 9
    ], dtype=float)

    return features


def extract_multi_month_features(user_id: int, monthly_income: float,
                                 n_months: int = 3) -> Optional[np.ndarray]:
    """
    Average feature vectors over n_months for a more stable personality estimate.
    Returns None if no months have sufficient data.
    """
    from datetime import date
    today  = date.today()
    vecs   = []

    for offset in range(n_months):
        m = today.month - offset
        y = today.year
        while m <= 0:
            m += 12
            y -= 1
        vec = extract_user_features(user_id, m, y, monthly_income)
        if vec is not None:
            vecs.append(vec)

    if not vecs:
        return None
    return np.mean(vecs, axis=0)


# ── Training ───────────────────────────────────────────────────────────────────

def train_behavior_model(verbose: bool = True) -> dict:
    """
    Fit KMeans(k=4) on all demo users' feature vectors.
    Saves kmeans + scaler to models/.
    """
    from sklearn.cluster import KMeans
    from sklearn.preprocessing import StandardScaler
    from app.models.user import User
    from datetime import date

    today   = date.today()
    all_vecs = []
    user_ids = []

    users = User.query.filter(User.monthly_income > 0).all()
    for user in users:
        vec = extract_multi_month_features(user.id, user.monthly_income, n_months=3)
        if vec is not None:
            all_vecs.append(vec)
            user_ids.append(user.id)

    if len(all_vecs) < 4:
        # Not enough real data — generate synthetic vectors for each personality
        if verbose:
            print("  Not enough real data — using synthetic cluster seeds")
        all_vecs = _synthetic_cluster_seeds()
        user_ids = list(range(len(all_vecs)))

    X = np.array(all_vecs)

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    kmeans = KMeans(
        n_clusters=4,
        random_state=42,
        n_init=20,
        max_iter=500,
    )
    kmeans.fit(X_scaled)

    # Assign personality labels to cluster indices by inspecting centroids
    # Feature 0 = expense_ratio (higher → Impulsive/Luxury)
    # Feature 1 = savings_rate  (higher → Saver)
    # Feature 2 = avg_amount    (higher → Luxury)
    # Feature 3 = txn_freq      (higher → Impulsive)
    centroids    = scaler.inverse_transform(kmeans.cluster_centers_)
    label_map    = _assign_labels(centroids)

    joblib.dump({"kmeans": kmeans, "label_map": label_map}, KMEANS_PATH)
    joblib.dump(scaler, SCALER_PATH)

    if verbose:
        print(f"  Trained on {len(all_vecs)} user-vectors")
        print(f"  Cluster label mapping: {label_map}")
        inertia = kmeans.inertia_
        print(f"  KMeans inertia: {inertia:.2f}")

    return {
        "n_samples":  len(all_vecs),
        "label_map":  label_map,
        "inertia":    float(kmeans.inertia_),
    }


def _assign_labels(centroids: np.ndarray) -> dict[int, str]:
    """
    Heuristically assign personality labels to cluster indices.
    Uses centroid values for expense_ratio (0), savings_rate (1),
    avg_amount (2), txn_frequency (3).
    """
    # Score each centroid on each personality axis
    n = len(centroids)

    # Saver:     lowest expense_ratio, highest savings_rate
    # Impulsive: highest txn_frequency, moderate amounts
    # Luxury:    highest avg_amount, high non-essential
    # Balanced:  closest to middle on all axes

    saver_scores    = -centroids[:, 0] + centroids[:, 1]    # low expense + high savings
    impulsive_scores = centroids[:, 3]                        # high frequency
    luxury_scores    = centroids[:, 2]                        # high avg amount
    # balanced = lowest max-deviation from mean
    deviations = np.abs(centroids - centroids.mean(axis=0)).max(axis=1)
    balanced_scores = -deviations

    assigned: dict[int, str] = {}
    used_labels = set()
    remaining   = list(range(n))

    for label, scores in [
        ("Saver",    saver_scores),
        ("Luxury",   luxury_scores),
        ("Impulsive", impulsive_scores),
        ("Balanced", balanced_scores),
    ]:
        # Pick the best unassigned cluster
        best = max(remaining, key=lambda i: scores[i])
        assigned[best] = label
        used_labels.add(label)
        remaining.remove(best)
        if not remaining:
            break

    return assigned


def _synthetic_cluster_seeds() -> list[np.ndarray]:
    """
    Synthetic feature vectors that represent each of the 4 personalities.
    Used as training data when real user data is sparse.
    """
    return [
        # [expense_ratio, savings_rate, avg_amount, txn_freq,
        #  non_essential_pct, essential_pct, food_pct, shopping_pct, entertain_pct, transport_pct]

        # 12× Balanced
        *[np.array([70, 30, 500, 45, 35, 65, 20, 10, 8, 10]) + np.random.RandomState(i).randn(10)*3
          for i in range(12)],

        # 12× Impulsive
        *[np.array([88, 12, 250, 70, 55, 45, 30, 18, 15, 12]) + np.random.RandomState(i+20).randn(10)*3
          for i in range(12)],

        # 12× Saver
        *[np.array([45, 55, 350, 30, 20, 80, 15, 5, 4, 8]) + np.random.RandomState(i+40).randn(10)*3
          for i in range(12)],

        # 12× Luxury
        *[np.array([95, 5, 1800, 35, 65, 35, 20, 25, 12, 10]) + np.random.RandomState(i+60).randn(10)*3
          for i in range(12)],
    ]


# ── Inference ──────────────────────────────────────────────────────────────────

class BehaviorClassifier:
    """Singleton wrapper around the trained KMeans model."""

    _instance: Optional["BehaviorClassifier"] = None

    def __init__(self):
        bundle       = joblib.load(KMEANS_PATH)
        self._kmeans = bundle["kmeans"]
        self._labels = bundle["label_map"]
        self._scaler = joblib.load(SCALER_PATH)

    @classmethod
    def get(cls) -> "BehaviorClassifier":
        if cls._instance is None:
            if not KMEANS_PATH.exists() or not SCALER_PATH.exists():
                raise FileNotFoundError("Behavior model not found. Run train_behavior_model().")
            cls._instance = cls()
        return cls._instance

    @classmethod
    def reset(cls):
        cls._instance = None

    def predict(self, features: np.ndarray) -> dict:
        """
        Predict personality type and return scores.
        Returns:
            {
              "personality": "Balanced",
              "cluster":     2,
              "distances":   {"Balanced": 0.3, "Saver": 1.2, ...}
            }
        """
        X_scaled   = self._scaler.transform(features.reshape(1, -1))
        cluster    = int(self._kmeans.predict(X_scaled)[0])
        personality = self._labels.get(cluster, "Balanced")

        # Distance to each cluster centre → confidence proxy
        dists = self._kmeans.transform(X_scaled)[0]
        dist_map = {
            self._labels.get(i, f"C{i}"): round(float(dists[i]), 3)
            for i in range(len(dists))
        }

        return {
            "personality": personality,
            "cluster":     cluster,
            "distances":   dist_map,
        }


def train_if_models_missing(verbose: bool = False) -> bool:
    """Auto-train if model files are absent. Returns True if training ran."""
    if KMEANS_PATH.exists() and SCALER_PATH.exists():
        return False
    if verbose:
        print("🤖 Auto-training behavior clustering model...")
    train_behavior_model(verbose=verbose)
    return True


# ── Health Score Engine ────────────────────────────────────────────────────────

HEALTH_WEIGHTS = {
    "savings_rate":       0.30,  # Most important
    "expense_ratio":      0.25,
    "essential_ratio":    0.15,
    "budget_adherence":   0.15,
    "txn_diversity":      0.10,
    "no_anomalies":       0.05,
}


def compute_health_score(user_id: int, month: int, year: int,
                         monthly_income: float) -> dict:
    """
    Compute a 0-100 Financial Health Score using a weighted rule engine.

    Components:
      savings_rate      — 30% weight (target ≥ 20%)
      expense_ratio     — 25% weight (target ≤ 70%)
      essential_ratio   — 15% weight (essential ≥ 60% is healthy)
      budget_adherence  — 15% weight (% categories within budget)
      txn_diversity     — 10% weight (spending spread across categories)
      no_anomalies      —  5% weight (penalise anomalous txns)
    """
    from sqlalchemy import func, extract as sa_extract
    from app.extensions import db
    from app.models.transaction import Transaction
    from app.models.budget import Budget
    from app.models.anomaly import AnomalyLog

    # ── Raw data ──
    txns = (
        Transaction.query
        .filter_by(user_id=user_id)
        .filter(
            sa_extract("month", Transaction.date) == month,
            sa_extract("year",  Transaction.date) == year,
        )
        .all()
    )

    if not txns:
        return {
            "score": 0, "grade": "N/A", "components": {}, "tip": "Add transactions to compute your score.",
            "raw": {"savings_rate": 0, "expense_ratio": 0, "ess_ratio": 0,
                    "bud_pct": 0, "diversity": 0, "anomalies": 0},
        }

    total_spend   = sum(t.amount for t in txns)
    income        = monthly_income if monthly_income > 0 else total_spend * 1.5
    savings_rate  = max(0, (income - total_spend) / income * 100)
    expense_ratio = min(total_spend / income * 100, 150)

    # Essential ratio
    essential   = sum(t.amount for t in txns if t.category and t.category.is_essential)
    ess_ratio   = (essential / total_spend * 100) if total_spend else 0

    # Budget adherence
    budgets = Budget.query.filter_by(user_id=user_id, month=month, year=year).all()
    if budgets:
        within  = sum(1 for b in budgets if b.spent_amount <= b.budgeted_amount)
        bud_pct = within / len(budgets) * 100
    else:
        bud_pct = 60.0   # neutral if no budgets set

    # Transaction diversity (Shannon entropy across categories)
    cat_counts: dict[str, float] = {}
    for t in txns:
        cat = t.category.name if t.category else "Others"
        cat_counts[cat] = cat_counts.get(cat, 0) + t.amount
    if cat_counts:
        total = sum(cat_counts.values())
        probs = [v / total for v in cat_counts.values()]
        import math
        entropy    = -sum(p * math.log2(p) for p in probs if p > 0)
        max_entropy = math.log2(max(len(cat_counts), 1))
        diversity  = (entropy / max_entropy * 100) if max_entropy else 0
    else:
        diversity = 0

    # Anomaly penalty
    anomaly_count = (
        AnomalyLog.query
        .filter_by(user_id=user_id)
        .join(Transaction, AnomalyLog.transaction_id == Transaction.id)
        .filter(
            sa_extract("month", Transaction.date) == month,
            sa_extract("year",  Transaction.date) == year,
        )
        .count()
    )
    anomaly_score = max(0, 100 - anomaly_count * 20)

    # ── Component scores (each 0-100) ──
    components = {
        "savings_rate":    _score_savings_rate(savings_rate),
        "expense_ratio":   _score_expense_ratio(expense_ratio),
        "essential_ratio": _score_essential_ratio(ess_ratio),
        "budget_adherence": min(bud_pct, 100),
        "txn_diversity":   min(diversity, 100),
        "no_anomalies":    anomaly_score,
    }

    # ── Weighted sum ──
    score = sum(components[k] * HEALTH_WEIGHTS[k] for k in components)
    score = round(min(max(score, 0), 100), 1)

    return {
        "score":      score,
        "grade":      _grade(score),
        "components": {k: round(v, 1) for k, v in components.items()},
        "raw": {
            "savings_rate":  round(savings_rate, 1),
            "expense_ratio": round(expense_ratio, 1),
            "ess_ratio":     round(ess_ratio, 1),
            "bud_pct":       round(bud_pct, 1),
            "diversity":     round(diversity, 1),
            "anomalies":     anomaly_count,
        },
        "tip": _health_tip(score, components),
    }


def _score_savings_rate(rate: float) -> float:
    """0-100 score: full marks at ≥ 30%, zero below 0%."""
    if rate >= 30:  return 100
    if rate >= 20:  return 80 + (rate - 20) * 2
    if rate >= 10:  return 50 + (rate - 10) * 3
    if rate >= 0:   return rate * 5
    return 0


def _score_expense_ratio(ratio: float) -> float:
    """0-100 score: full marks at ≤ 60%, zero at ≥ 120%."""
    if ratio <= 60:  return 100
    if ratio <= 80:  return 100 - (ratio - 60) * 3
    if ratio <= 100: return 40  - (ratio - 80) * 1.5
    return max(0, 10 - (ratio - 100))


def _score_essential_ratio(ess: float) -> float:
    """0-100: spending ≥ 60% on essentials is healthy."""
    if ess >= 70:  return 100
    if ess >= 60:  return 80 + (ess - 60) * 2
    if ess >= 40:  return 40 + (ess - 40) * 2
    return max(0, ess)


def _grade(score: float) -> str:
    if score >= 85: return "A+"
    if score >= 75: return "A"
    if score >= 65: return "B+"
    if score >= 55: return "B"
    if score >= 45: return "C"
    if score >= 35: return "D"
    return "F"


def _health_tip(score: float, components: dict) -> str:
    worst = min(components, key=components.get)
    tips  = {
        "savings_rate":    "Try to save at least 20% of your income each month.",
        "expense_ratio":   "Your spending exceeds 70% of income — consider a monthly budget.",
        "essential_ratio": "More than half your spending is non-essential. Focus on needs first.",
        "budget_adherence":"Set category budgets and stick to them to improve discipline.",
        "txn_diversity":   "Your spending is concentrated in a few categories — diversify wisely.",
        "no_anomalies":    "Unusual transactions detected — review your recent expenses.",
    }
    return tips.get(worst, "Keep tracking your expenses for a better score.")
