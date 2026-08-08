"""
Recommendation Engine
Generates personality-adaptive budget-saving suggestions.

Priority levels: 1=High, 2=Medium, 3=Low
Sources: rule-based triggers + personality-aware templates

Entry points:
  generate_recommendations(user, month, year) → list[Recommendation]
  get_recommendations_page_data(user)         → full page bundle
"""

from __future__ import annotations

from datetime import date
from app.extensions import db


# ── Recommendation Templates ───────────────────────────────────────────────────

PERSONALITY_TIPS = {
    "Impulsive": [
        ("Entertainment", "You spent {pct}% on entertainment this month. "
         "Setting a weekly cap of ₹{cap:,.0f} could save you ₹{save:,.0f}/month.", 1),
        ("Food",          "Frequent food orders detected ({count} transactions). "
         "Cooking at home twice a week could save ₹{save:,.0f}.", 2),
        ("Shopping",      "You made {count} shopping transactions. "
         "Try a 24-hour rule before non-essential purchases.", 2),
    ],
    "Luxury": [
        ("Shopping",      "Your avg shopping transaction is ₹{avg:,.0f} — "
         "3× your overall average. Consider a monthly luxury budget of ₹{cap:,.0f}.", 1),
        ("Travel",        "Travel spending at {pct}% of income. "
         "Booking 3 weeks early typically saves 20–30%.", 2),
        ("Entertainment", "Premium subscriptions cost ₹{amount:,.0f}/month. "
         "Auditing unused subscriptions could free up ₹{save:,.0f}.", 2),
    ],
    "Saver": [
        ("Healthcare",    "Great discipline! Consider allocating ₹{cap:,.0f} "
         "to healthcare to avoid large one-time expenses.", 3),
        ("Education",     "Your savings rate is excellent. "
         "Investing ₹{save:,.0f}/month in index funds could grow to ₹{grow:,.0f} in 5 years.", 3),
    ],
    "Balanced": [
        ("Food",          "Food at {pct}% of expenses. Reducing restaurant visits "
         "by 20% could save ₹{save:,.0f}/month.", 2),
        ("Shopping",      "Shopping spending up {delta}% vs last month. "
         "A spending review could identify ₹{save:,.0f} in savings.", 2),
    ],
}

GENERIC_TIPS = [
    ("Bills",         "Set up auto-pay for recurring bills to avoid late fees.", 3),
    ("Transport",     "Transport at {pct}% of expenses. "
     "Carpooling or public transport 3×/week could save ₹{save:,.0f}.", 2),
    ("Groceries",     "Buy groceries in bulk for non-perishables — "
     "typically saves 15–20% vs daily purchases.", 3),
]


# ── Core Generator ────────────────────────────────────────────────────────────

def generate_recommendations(user, month: int, year: int) -> list:
    """
    Generate personalised Recommendation objects for this user-month.
    Clears old unread recommendations before creating new ones.
    Returns list of saved Recommendation ORM objects.
    """
    from app.models.recommendation import Recommendation
    from app.models.behavior import BehaviorProfile
    from app.services.analytics_service import get_category_breakdown, get_monthly_kpis
    from app.models.budget import Budget

    # Delete old unread recommendations older than 30 days
    from datetime import datetime, timezone, timedelta
    cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=30)
    Recommendation.query.filter(
        Recommendation.user_id == user.id,
        Recommendation.is_read == False,
        Recommendation.created_at < cutoff,
    ).delete()
    db.session.commit()

    kpis      = get_monthly_kpis(user.id, month, year, user.monthly_income or 0)
    cat_data  = get_category_breakdown(user.id, month, year)
    profile   = BehaviorProfile.query.filter_by(user_id=user.id).first()
    personality = profile.personality_type if profile else "Balanced"

    if kpis["txn_count"] == 0:
        return []

    total_expense = kpis["expense"]
    income        = user.monthly_income or total_expense * 1.5
    savings_rate  = kpis["savings_rate"]

    # Build category lookup: name → {amount, count, pct}
    cat_map = {c["name"]: c for c in cat_data["categories"]}

    recs = []

    # ── 1. Savings rate alert ──────────────────────────────────────────────────
    if savings_rate < 10:
        recs.append(_make_rec(
            user_id=user.id,
            category="Overall",
            message=f"Your savings rate is only {savings_rate:.1f}% — well below the recommended 20%. "
                    f"Cutting ₹{income * 0.1:,.0f} from expenses would bring you to 10%.",
            potential_saving=round(income * 0.10, 2),
            priority=1,
        ))
    elif savings_rate < 20:
        gap = round((0.20 - savings_rate / 100) * income, 2)
        recs.append(_make_rec(
            user_id=user.id,
            category="Overall",
            message=f"Savings rate at {savings_rate:.1f}%. Reducing expenses by ₹{gap:,.0f} "
                    f"would hit the 20% target.",
            potential_saving=gap,
            priority=2,
        ))

    # ── 2. Over-budget categories ──────────────────────────────────────────────
    budgets = Budget.query.filter_by(user_id=user.id, month=month, year=year).all()
    for b in budgets:
        if b.spent_amount > b.budgeted_amount * 1.1:
            cat = b.category
            over = b.spent_amount - b.budgeted_amount
            recs.append(_make_rec(
                user_id=user.id,
                category=cat.name if cat else "Unknown",
                message=f"You exceeded your {cat.name if cat else 'category'} budget by "
                        f"₹{over:,.0f} ({b.utilization_pct:.0f}% utilised). "
                        f"Consider raising the budget or reducing spending.",
                potential_saving=round(over, 2),
                priority=1,
            ))

    # ── 3. High-spend category alerts ─────────────────────────────────────────
    for cat_name, cat_info in cat_map.items():
        pct    = cat_info["pct"]
        amount = cat_info["amount"]
        count  = cat_info["count"]

        # Food > 30% of expenses
        if cat_name == "Food" and pct > 30:
            save = round(amount * 0.20, 2)
            recs.append(_make_rec(
                user_id=user.id, category="Food",
                message=f"Food spending at {pct:.0f}% of your expenses (₹{amount:,.0f}). "
                        f"Reducing restaurant visits by 20% could save ₹{save:,.0f}/month.",
                potential_saving=save, priority=2,
            ))

        # Entertainment > 15%
        if cat_name == "Entertainment" and pct > 15:
            save = round(amount * 0.30, 2)
            cap  = round(income * 0.08, 2)
            recs.append(_make_rec(
                user_id=user.id, category="Entertainment",
                message=f"Entertainment at {pct:.0f}% of expenses. "
                        f"A monthly cap of ₹{cap:,.0f} could save ₹{save:,.0f}.",
                potential_saving=save, priority=2,
            ))

        # Shopping > 20%
        if cat_name == "Shopping" and pct > 20:
            save = round(amount * 0.25, 2)
            recs.append(_make_rec(
                user_id=user.id, category="Shopping",
                message=f"Shopping at {pct:.0f}% of expenses ({count} transactions). "
                        f"A 25% reduction could free ₹{save:,.0f}/month.",
                potential_saving=save, priority=1 if pct > 30 else 2,
            ))

    # ── 4. Personality-specific tips ──────────────────────────────────────────
    tips = PERSONALITY_TIPS.get(personality, PERSONALITY_TIPS["Balanced"])
    for cat_name, template, priority in tips[:2]:
        if cat_name in cat_map:
            cat_info = cat_map[cat_name]
            try:
                msg = template.format(
                    pct=round(cat_info["pct"], 0),
                    count=cat_info["count"],
                    amount=cat_info["amount"],
                    avg=cat_info["amount"] / max(cat_info["count"], 1),
                    cap=round(income * 0.08, 0),
                    save=round(cat_info["amount"] * 0.20, 0),
                    delta=15,
                    grow=round(cat_info["amount"] * 0.20 * 12 * 5 * 1.12, 0),
                )
                recs.append(_make_rec(
                    user_id=user.id, category=cat_name,
                    message=msg, potential_saving=round(cat_info["amount"] * 0.20, 2),
                    priority=priority,
                ))
            except (KeyError, ZeroDivisionError):
                pass

    # ── 5. Goal-based tip ─────────────────────────────────────────────────────
    from app.models.goal import SavingsGoal
    goals = SavingsGoal.query.filter_by(user_id=user.id, is_achieved=False).all()
    for goal in goals[:1]:
        if goal.monthly_target and goal.monthly_target > 0:
            curr_savings = max(0, income - total_expense)
            if curr_savings < goal.monthly_target:
                shortfall = goal.monthly_target - curr_savings
                recs.append(_make_rec(
                    user_id=user.id, category="Savings Goal",
                    message=f"To reach '{goal.goal_name}', you need ₹{goal.monthly_target:,.0f}/month. "
                            f"Current savings: ₹{curr_savings:,.0f}. "
                            f"Reduce expenses by ₹{shortfall:,.0f} to stay on track.",
                    potential_saving=round(shortfall, 2),
                    priority=2,
                ))

    # Deduplicate and limit to top 8 by priority
    seen_cats = set()
    final = []
    for r in sorted(recs, key=lambda x: (x.priority, -x.potential_saving)):
        if r.category not in seen_cats or r.category in ("Overall", "Savings Goal"):
            seen_cats.add(r.category)
            db.session.add(r)
            final.append(r)
        if len(final) >= 8:
            break

    db.session.commit()
    return final


def _make_rec(user_id, category, message, potential_saving, priority):
    from app.models.recommendation import Recommendation
    return Recommendation(
        user_id=user_id,
        category=category,
        message=message,
        potential_saving=potential_saving,
        priority=priority,
    )


# ── Page Data Bundle ──────────────────────────────────────────────────────────

def get_recommendations_page_data(user) -> dict:
    """Bundle all data for the recommendations/advisor page."""
    from app.models.recommendation import Recommendation
    from app.models.anomaly import AnomalyLog
    from app.models.transaction import Transaction
    from app.services.analytics_service import get_monthly_kpis

    today = date.today()
    m, y  = today.month, today.year

    # Generate fresh recommendations
    recs  = generate_recommendations(user, m, y)

    # Fetch existing recommendations (including older ones)
    all_recs = (
        Recommendation.query
        .filter_by(user_id=user.id)
        .order_by(Recommendation.priority, Recommendation.created_at.desc())
        .limit(20)
        .all()
    )

    # Recent anomalies
    anomalies = (
        AnomalyLog.query
        .filter_by(user_id=user.id)
        .order_by(AnomalyLog.flagged_at.desc())
        .limit(10)
        .all()
    )

    kpis = get_monthly_kpis(user.id, m, y, user.monthly_income or 0)

    # Potential total savings
    total_saving = sum(r.potential_saving for r in all_recs if r.potential_saving)

    return {
        "recommendations": all_recs,
        "anomalies":       anomalies,
        "kpis":            kpis,
        "total_saving":    round(total_saving, 2),
        "high_priority":   [r for r in all_recs if r.priority == 1],
        "medium_priority": [r for r in all_recs if r.priority == 2],
        "low_priority":    [r for r in all_recs if r.priority == 3],
    }
