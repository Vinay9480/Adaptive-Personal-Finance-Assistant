"""
Behavior Service — computes and persists user spending personality.

Main entry points:
  compute_and_save_profile(user)  → BehaviorProfile (updated in DB)
  get_or_compute_profile(user)    → BehaviorProfile (cached or fresh)
  get_behavior_page_data(user)    → all data needed for the behavior page
"""

from __future__ import annotations

from datetime import date
from app.extensions import db


def compute_and_save_profile(user) -> "BehaviorProfile":
    """
    Run KMeans + health score for this user and persist to behavior_profiles table.
    Returns the updated BehaviorProfile ORM object.
    """
    from app.ml.behavior_model import (
        extract_multi_month_features,
        compute_health_score,
        BehaviorClassifier,
        train_behavior_model,
        KMEANS_PATH, SCALER_PATH,
    )
    from app.models.behavior import BehaviorProfile

    today = date.today()

    # Ensure model exists
    if not KMEANS_PATH.exists() or not SCALER_PATH.exists():
        train_behavior_model(verbose=False)
        BehaviorClassifier.reset()

    # Extract feature vector (average over last 3 months)
    features = extract_multi_month_features(user.id, user.monthly_income or 0, n_months=3)

    if features is None:
        # Not enough data — use neutral defaults
        personality = "Balanced"
        scores      = dict(savings_score=50, risk_score=50, luxury_score=50,
                           impulse_score=50, discipline_score=50, health_score=50)
    else:
        clf         = BehaviorClassifier.get()
        result      = clf.predict(features)
        personality = result["personality"]

        # Derive secondary scores from features
        expense_ratio = float(features[0])
        savings_rate  = float(features[1])
        avg_amount    = float(features[2])
        txn_freq      = float(features[3])
        non_ess_pct   = float(features[4])

        scores = {
            "savings_score":    min(savings_rate * 2, 100),
            "risk_score":       min(expense_ratio,     100),
            "luxury_score":     min(avg_amount / 50,   100),
            "impulse_score":    min(txn_freq,           100),
            "discipline_score": max(0, 100 - expense_ratio),
        }

        # Health score — use most recent month that has transaction data
        from app.models.transaction import Transaction as _T
        latest_txn = _T.query.filter_by(user_id=user.id)\
                              .order_by(_T.date.desc()).first()
        h_m = latest_txn.date.month if latest_txn else today.month
        h_y = latest_txn.date.year  if latest_txn else today.year
        health = compute_health_score(user.id, h_m, h_y,
                                      user.monthly_income or 0)
        scores["health_score"] = health["score"]

    # Upsert BehaviorProfile
    profile = BehaviorProfile.query.filter_by(user_id=user.id).first()
    if not profile:
        profile = BehaviorProfile(user_id=user.id)
        db.session.add(profile)

    profile.personality_type = personality
    for k, v in scores.items():
        setattr(profile, k, round(float(v), 1))

    from datetime import datetime, timezone
    profile.last_updated = datetime.now(timezone.utc).replace(tzinfo=None)
    db.session.commit()
    return profile


def get_or_compute_profile(user) -> "BehaviorProfile":
    """Return cached BehaviorProfile, or compute fresh if missing."""
    from app.models.behavior import BehaviorProfile
    profile = BehaviorProfile.query.filter_by(user_id=user.id).first()
    if not profile:
        profile = compute_and_save_profile(user)
    return profile


def get_behavior_page_data(user) -> dict:
    """Bundle all data needed to render the behavior/personality page."""
    from app.ml.behavior_model import compute_health_score, extract_multi_month_features
    from app.services.analytics_service import get_category_breakdown, get_monthly_kpis

    today = date.today()

    # Use most recent month that has transaction data
    from app.models.transaction import Transaction as _T
    latest_txn = _T.query.filter_by(user_id=user.id).order_by(_T.date.desc()).first()
    m = latest_txn.date.month if latest_txn else today.month
    y = latest_txn.date.year  if latest_txn else today.year

    profile   = compute_and_save_profile(user)
    health    = compute_health_score(user.id, m, y, user.monthly_income or 0)
    kpis      = get_monthly_kpis(user.id, m, y, user.monthly_income or 0)
    cats      = get_category_breakdown(user.id, m, y)
    features  = extract_multi_month_features(user.id, user.monthly_income or 0, n_months=3)

    # Spider/radar chart data for personality scores
    radar_data = {
        "labels": ["Savings", "Discipline", "Risk", "Luxury", "Impulse"],
        "values": [
            profile.savings_score,
            profile.discipline_score,
            profile.risk_score,
            profile.luxury_score,
            profile.impulse_score,
        ],
    }

    # Personality comparison — how this user compares to ideal
    IDEAL_SCORES = {
        "Saver":     [90, 88, 15, 10, 12],
        "Balanced":  [68, 72, 35, 30, 28],
        "Impulsive": [20, 25, 70, 40, 80],
        "Luxury":    [15, 30, 55, 88, 45],
    }
    radar_data["ideal"] = IDEAL_SCORES.get(profile.personality_type, IDEAL_SCORES["Balanced"])

    # All personality types for comparison table
    all_personalities = {
        pt: {
            "icon":        meta["icon"],
            "color":       meta["color"],
            "description": meta["description"],
            "is_current":  pt == profile.personality_type,
        }
        for pt, meta in profile.PERSONALITY_META.items()
    }

    return {
        "profile":           profile,
        "health":            health,
        "kpis":              kpis,
        "categories":        cats,
        "radar":             radar_data,
        "all_personalities": all_personalities,
        "has_data":          kpis["txn_count"] > 0,
    }
