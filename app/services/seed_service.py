"""
Seed Service — populates demo accounts, merchant dictionary,
and all supporting reference data.

Demo accounts (5 users × 4 personality types):
  admin@financeiq.com  / admin123   — Admin / Balanced
  demo@financeiq.com   / demo123    — Balanced Spender
  riya@financeiq.com   / demo123    — Impulsive Spender
  priya@financeiq.com  / demo123    — Saver
  arjun@financeiq.com  / demo123    — Luxury Spender
"""

from __future__ import annotations
import random
from datetime import date, datetime, timedelta
from app.extensions import db


# ── Merchant Dictionary ────────────────────────────────────────────────────────

MERCHANT_MAP: list[tuple[str, str, bool]] = [
    # (merchant_name, category_name, is_indian)
    # Food
    ("Zomato",          "Food", True),
    ("Swiggy",          "Food", True),
    ("McDonald's",      "Food", True),
    ("Domino's",        "Food", True),
    ("Pizza Hut",       "Food", True),
    ("KFC",             "Food", True),
    ("Subway",          "Food", True),
    ("Cafe Coffee Day", "Food", True),
    ("Starbucks",       "Food", True),
    ("Biryani Blues",   "Food", True),
    ("MTR Foods",       "Food", True),
    ("Haldiram",        "Food", True),
    ("Barbeque Nation", "Food", True),
    ("Burger King",     "Food", True),
    ("Udupi Palace",    "Food", True),
    # Groceries
    ("BigBasket",       "Groceries", True),
    ("Grofers",         "Groceries", True),
    ("D-Mart",          "Groceries", True),
    ("More Supermarket","Groceries", True),
    ("Reliance Fresh",  "Groceries", True),
    ("Spencer's",       "Groceries", True),
    ("Nature's Basket", "Groceries", True),
    ("Blinkit",         "Groceries", True),
    ("Zepto",           "Groceries", True),
    # Transport
    ("Ola",             "Transport", True),
    ("Uber",            "Transport", True),
    ("Rapido",          "Transport", True),
    ("InDrive",         "Transport", True),
    ("BMTC",            "Transport", True),
    ("KSRTC",           "Transport", True),
    ("Indian Railways", "Transport", True),
    ("IRCTC",           "Transport", True),
    ("Metro Rail",      "Transport", True),
    ("Namma Metro",     "Transport", True),
    ("HP Petrol",       "Transport", True),
    ("Indian Oil",      "Transport", True),
    ("Shell",           "Transport", True),
    # Bills
    ("BESCOM",          "Bills", True),
    ("BWSSB",           "Bills", True),
    ("Airtel",          "Bills", True),
    ("Jio",             "Bills", True),
    ("Vi Vodafone",     "Bills", True),
    ("BSNL",            "Bills", True),
    ("Tata Sky",        "Bills", True),
    ("Hathway",         "Bills", True),
    ("ACT Fibernet",    "Bills", True),
    ("LIC Premium",     "Bills", True),
    # Shopping
    ("Amazon",          "Shopping", True),
    ("Flipkart",        "Shopping", True),
    ("Myntra",          "Shopping", True),
    ("Meesho",          "Shopping", True),
    ("Nykaa",           "Shopping", True),
    ("Ajio",            "Shopping", True),
    ("Westside",        "Shopping", True),
    ("Pantaloons",      "Shopping", True),
    ("H&M",             "Shopping", True),
    ("Zara",            "Shopping", False),
    ("Max Fashion",     "Shopping", True),
    # Entertainment
    ("BookMyShow",      "Entertainment", True),
    ("Netflix",         "Entertainment", False),
    ("Amazon Prime",    "Entertainment", True),
    ("Hotstar",         "Entertainment", True),
    ("SonyLIV",         "Entertainment", True),
    ("Spotify",         "Entertainment", False),
    ("YouTube Premium", "Entertainment", False),
    ("Zee5",            "Entertainment", True),
    ("JioSaavn",        "Entertainment", True),
    ("Gaana",           "Entertainment", True),
    # Healthcare
    ("Apollo Pharmacy", "Healthcare", True),
    ("MedPlus",         "Healthcare", True),
    ("1mg",             "Healthcare", True),
    ("PharmEasy",       "Healthcare", True),
    ("Practo",          "Healthcare", True),
    ("Netmeds",         "Healthcare", True),
    ("Fortis Hospital", "Healthcare", True),
    ("Manipal Hospitals","Healthcare", True),
    # Education
    ("Udemy",           "Education", False),
    ("Coursera",        "Education", False),
    ("BYJU'S",          "Education", True),
    ("Unacademy",       "Education", True),
    ("Scaler Academy",  "Education", True),
    ("GeeksforGeeks",   "Education", True),
    ("LeetCode Premium","Education", False),
    # Travel
    ("MakeMyTrip",      "Travel", True),
    ("Goibibo",         "Travel", True),
    ("EaseMyTrip",      "Travel", True),
    ("Cleartrip",       "Travel", True),
    ("Yatra",           "Travel", True),
    ("OYO Rooms",       "Travel", True),
    ("Treebo Hotels",   "Travel", True),
    ("FabHotels",       "Travel", True),
    ("IndiGo",          "Travel", True),
    ("Air India",       "Travel", True),
    ("SpiceJet",        "Travel", True),
    ("Vistara",         "Travel", True),
    # Others
    ("PayTM",           "Others", True),
    ("Google Pay",      "Others", True),
    ("PhonePe",         "Others", True),
    ("ATM Withdrawal",  "Others", True),
    ("Bank Transfer",   "Others", True),
]


# ── Demo User Definitions ──────────────────────────────────────────────────────

DEMO_USERS = [
    {
        "email":          "admin@financeiq.com",
        "password":       "admin123",
        "full_name":      "Admin User",
        "age":            28,
        "occupation":     "System Administrator",
        "city":           "Hubli",
        "monthly_income": 60000.0,
        "avatar_color":   "#6C63FF",
        "personality":    "Balanced",
        "role":           "admin",
    },
    {
        "email":          "demo@financeiq.com",
        "password":       "demo123",
        "full_name":      "Rahul Sharma",
        "age":            26,
        "occupation":     "Software Engineer",
        "city":           "Bengaluru",
        "monthly_income": 75000.0,
        "avatar_color":   "#6C63FF",
        "personality":    "Balanced",
    },
    {
        "email":          "riya@financeiq.com",
        "password":       "demo123",
        "full_name":      "Riya Verma",
        "age":            23,
        "occupation":     "Marketing Executive",
        "city":           "Mumbai",
        "monthly_income": 45000.0,
        "avatar_color":   "#F59E0B",
        "personality":    "Impulsive",
    },
    {
        "email":          "priya@financeiq.com",
        "password":       "demo123",
        "full_name":      "Priya Nair",
        "age":            30,
        "occupation":     "Data Analyst",
        "city":           "Pune",
        "monthly_income": 80000.0,
        "avatar_color":   "#22C55E",
        "personality":    "Saver",
    },
    {
        "email":          "arjun@financeiq.com",
        "password":       "demo123",
        "full_name":      "Arjun Reddy",
        "age":            32,
        "occupation":     "Product Manager",
        "city":           "Hyderabad",
        "monthly_income": 120000.0,
        "avatar_color":   "#EF4444",
        "personality":    "Luxury",
    },
]


# ── Personality Transaction Profiles ──────────────────────────────────────────

PERSONALITY_PROFILES = {
    "Balanced": {
        "Food":          0.20,
        "Groceries":     0.12,
        "Transport":     0.10,
        "Bills":         0.15,
        "Shopping":      0.10,
        "Entertainment": 0.08,
        "Healthcare":    0.05,
        "Education":     0.08,
        "Travel":        0.07,
        "Others":        0.05,
    },
    "Impulsive": {
        "Food":          0.30,
        "Groceries":     0.08,
        "Transport":     0.12,
        "Bills":         0.10,
        "Shopping":      0.18,
        "Entertainment": 0.15,
        "Healthcare":    0.02,
        "Education":     0.02,
        "Travel":        0.02,
        "Others":        0.01,
    },
    "Saver": {
        "Food":          0.15,
        "Groceries":     0.20,
        "Transport":     0.08,
        "Bills":         0.20,
        "Shopping":      0.05,
        "Entertainment": 0.04,
        "Healthcare":    0.10,
        "Education":     0.12,
        "Travel":        0.02,
        "Others":        0.04,
    },
    "Luxury": {
        "Food":          0.20,
        "Groceries":     0.05,
        "Transport":     0.10,
        "Bills":         0.08,
        "Shopping":      0.25,
        "Entertainment": 0.12,
        "Healthcare":    0.05,
        "Education":     0.05,
        "Travel":        0.08,
        "Others":        0.02,
    },
}

# How much of monthly income is spent (expense ratio per personality)
EXPENSE_RATIOS = {
    "Balanced": 0.70,
    "Impulsive": 0.88,
    "Saver":     0.45,
    "Luxury":    0.95,
}

# Average transactions per month per personality
TXN_COUNTS = {
    "Balanced": 45,
    "Impulsive": 70,
    "Saver":     30,
    "Luxury":    35,
}

PAYMENT_MODES = ["UPI", "UPI", "UPI", "Card", "Cash", "Net Banking"]


def seed_merchant_dictionary() -> int:
    """Insert merchant → category mappings. Returns count of new rows added."""
    from app.models.category import Category, MerchantDictionary
    added = 0
    for merchant_name, cat_name, is_indian in MERCHANT_MAP:
        if MerchantDictionary.query.filter_by(merchant_name=merchant_name).first():
            continue
        cat = Category.query.filter_by(name=cat_name).first()
        if not cat:
            continue
        db.session.add(MerchantDictionary(
            merchant_name=merchant_name,
            category_id=cat.id,
            is_indian=is_indian,
        ))
        added += 1
    db.session.commit()
    return added


def seed_demo_users() -> int:
    """Create demo user accounts. Returns count of new users added."""
    from app.models.user import User
    added = 0
    for ud in DEMO_USERS:
        if User.query.filter_by(email=ud["email"]).first():
            continue
        u = User(
            email=ud["email"],
            full_name=ud["full_name"],
            age=ud["age"],
            occupation=ud["occupation"],
            city=ud["city"],
            monthly_income=ud["monthly_income"],
            avatar_color=ud["avatar_color"],
            onboarding_complete=True,
        )
        u.set_password(ud["password"])
        db.session.add(u)
        db.session.flush()  # get u.id
        added += 1

    db.session.commit()
    return added


def seed_demo_transactions(months: int = 3) -> int:
    """
    Generate realistic transactions for each demo user covering
    the past `months` months.  Returns total rows inserted.
    """
    from app.models.user import User
    from app.models.transaction import Transaction
    from app.models.category import Category, MerchantDictionary

    categories  = {c.name: c for c in Category.query.all()}
    merchant_db = {m.merchant_name: m for m in MerchantDictionary.query.all()}

    # Group merchants by category name for quick lookup
    merchants_by_cat: dict[str, list[str]] = {}
    for m_name, m_obj in merchant_db.items():
        cat_name = next((c for c, co in categories.items() if co.id == m_obj.category_id), "Others")
        merchants_by_cat.setdefault(cat_name, []).append(m_name)

    total = 0
    today = date.today()

    for ud in DEMO_USERS:
        user = User.query.filter_by(email=ud["email"]).first()
        if not user:
            continue

        # Skip if already has transactions
        if Transaction.query.filter_by(user_id=user.id).count() > 0:
            continue

        personality = ud["personality"]
        profile     = PERSONALITY_PROFILES[personality]
        expense_ratio = EXPENSE_RATIOS[personality]
        monthly_expense = user.monthly_income * expense_ratio
        txn_count_per_month = TXN_COUNTS[personality]

        rng = random.Random(user.id * 42)  # deterministic per user

        for month_offset in range(months, 0, -1):
            # Start/end of month
            month_start = (today.replace(day=1) - timedelta(days=1)).replace(day=1)
            for _ in range(month_offset - 1):
                month_start = (month_start - timedelta(days=1)).replace(day=1)
            next_month = (month_start.replace(day=28) + timedelta(days=4)).replace(day=1)
            month_end  = next_month - timedelta(days=1)

            days_in_month = (month_end - month_start).days + 1

            for _ in range(txn_count_per_month):
                # Pick category according to weights
                cat_name = rng.choices(
                    list(profile.keys()),
                    weights=list(profile.values()),
                    k=1,
                )[0]

                # Amount: normal distribution centred at avg for that category
                base = (monthly_expense * profile[cat_name]) / max(
                    1, txn_count_per_month * profile[cat_name]
                )
                amount = max(10.0, round(rng.gauss(base, base * 0.35), 2))

                # Impulsive users spend more on weekends
                txn_day = month_start + timedelta(days=rng.randint(0, days_in_month - 1))

                # Pick merchant
                merch_list = merchants_by_cat.get(cat_name, ["Unknown Merchant"])
                merchant = rng.choice(merch_list)

                cat_obj = categories.get(cat_name)

                db.session.add(Transaction(
                    user_id=user.id,
                    date=txn_day,
                    amount=amount,
                    merchant=merchant,
                    description=f"{merchant} purchase",
                    category_id=cat_obj.id if cat_obj else None,
                    payment_mode=rng.choice(PAYMENT_MODES),
                    source="demo",
                ))
                total += 1

    db.session.commit()
    return total


def seed_demo_budgets() -> int:
    """Create monthly budgets for demo users based on their income and personality."""
    from app.models.user import User
    from app.models.budget import Budget
    from app.models.category import Category

    today  = date.today()
    month  = today.month
    year   = today.year
    cats   = {c.name: c for c in Category.query.all()}
    added  = 0

    for ud in DEMO_USERS:
        user = User.query.filter_by(email=ud["email"]).first()
        if not user:
            continue
        if Budget.query.filter_by(user_id=user.id, month=month, year=year).count() > 0:
            continue

        profile       = PERSONALITY_PROFILES[ud["personality"]]
        expense_ratio = EXPENSE_RATIOS[ud["personality"]]
        monthly_budget = user.monthly_income * expense_ratio

        for cat_name, weight in profile.items():
            cat = cats.get(cat_name)
            if not cat:
                continue
            budgeted = round(monthly_budget * weight, 2)
            db.session.add(Budget(
                user_id=user.id,
                category_id=cat.id,
                month=month,
                year=year,
                budgeted_amount=budgeted,
                spent_amount=0.0,
            ))
            added += 1

    db.session.commit()
    return added


def seed_demo_goals() -> int:
    """Seed one savings goal per demo user."""
    from app.models.user import User
    from app.models.goal import SavingsGoal

    GOALS = {
        "Balanced": ("Emergency Fund",        150000, 5000,  date(2027, 3, 31)),
        "Impulsive": ("New Smartphone",        25000,  2500,  date(2026, 12, 31)),
        "Saver":     ("Foreign Trip",          200000, 15000, date(2027, 6, 30)),
        "Luxury":    ("Sports Car Down Payment",500000, 40000, date(2028, 1, 1)),
    }
    added = 0
    for ud in DEMO_USERS:
        if ud.get("role") == "admin":
            continue
        user = User.query.filter_by(email=ud["email"]).first()
        if not user:
            continue
        if SavingsGoal.query.filter_by(user_id=user.id).count() > 0:
            continue

        goal_name, target, monthly, deadline = GOALS[ud["personality"]]
        saved = round(target * random.uniform(0.05, 0.35), 2)  # random initial progress
        db.session.add(SavingsGoal(
            user_id=user.id,
            goal_name=goal_name,
            target_amount=target,
            saved_amount=saved,
            monthly_target=monthly,
            deadline=deadline,
        ))
        added += 1

    db.session.commit()
    return added


def seed_behavior_profiles() -> int:
    """Create BehaviorProfile stubs for demo users (full ML in Phase 7)."""
    from app.models.user import User
    from app.models.behavior import BehaviorProfile

    SCORES = {
        "Balanced": dict(savings_score=68, risk_score=35, luxury_score=30,
                         impulse_score=28, discipline_score=72, health_score=71),
        "Impulsive": dict(savings_score=20, risk_score=70, luxury_score=40,
                          impulse_score=80, discipline_score=25, health_score=38),
        "Saver":     dict(savings_score=90, risk_score=15, luxury_score=10,
                          impulse_score=12, discipline_score=88, health_score=89),
        "Luxury":    dict(savings_score=15, risk_score=55, luxury_score=88,
                          impulse_score=45, discipline_score=30, health_score=42),
    }
    added = 0
    for ud in DEMO_USERS:
        if ud.get("role") == "admin":
            continue
        user = User.query.filter_by(email=ud["email"]).first()
        if not user or BehaviorProfile.query.filter_by(user_id=user.id).first():
            continue
        s = SCORES[ud["personality"]]
        db.session.add(BehaviorProfile(user_id=user.id, personality_type=ud["personality"], **s))
        added += 1

    db.session.commit()
    return added


def run_all_seeds(verbose: bool = True) -> dict:
    """Run all seeders in order. Returns summary dict."""
    results = {}

    results["merchants"]   = seed_merchant_dictionary()
    results["users"]       = seed_demo_users()
    results["transactions"] = seed_demo_transactions(months=3)
    results["budgets"]     = seed_demo_budgets()
    results["goals"]       = seed_demo_goals()
    results["behaviors"]   = seed_behavior_profiles()

    if verbose:
        print("\n── Seed Summary ──────────────────────────")
        for key, val in results.items():
            print(f"  {key:15s}: {val} rows added")
        print("──────────────────────────────────────────\n")

    return results
