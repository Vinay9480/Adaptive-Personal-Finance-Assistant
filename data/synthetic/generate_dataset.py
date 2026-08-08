"""
Synthetic Dataset Generator
Produces a CSV of ~15,000 labeled transactions from 50 simulated Indian users.
Output: data/synthetic/transactions.csv

Run: python data/synthetic/generate_dataset.py
"""

import random
import csv
import os
from datetime import date, timedelta
from pathlib import Path

OUTPUT_FILE = Path(__file__).parent / "transactions.csv"
SEED = 42
random.seed(SEED)

# ── Category definitions ───────────────────────────────────────────────────────

CATEGORIES = {
    "Food": {
        "merchants": [
            "Zomato", "Swiggy", "McDonald's", "Domino's", "Pizza Hut", "KFC",
            "Subway", "Cafe Coffee Day", "Starbucks", "Biryani Blues", "MTR Foods",
            "Haldiram", "Barbeque Nation", "Burger King", "Udupi Palace",
            "Paradise Biryani", "Meghana Foods", "Saravana Bhavan", "Punjabi Dhaba",
            "Hotel Darbar", "Chaayos", "Third Wave Coffee", "Blue Tokai",
        ],
        "keywords": [
            "food", "restaurant", "lunch", "dinner", "breakfast", "meal", "biryani",
            "pizza", "burger", "coffee", "tea", "snack", "order", "delivery", "dine",
            "thali", "paratha", "dosa", "idli", "vada",
        ],
        "amount_range": (50, 800),
        "is_essential": True,
    },
    "Groceries": {
        "merchants": [
            "BigBasket", "Blinkit", "Zepto", "D-Mart", "Reliance Fresh",
            "More Supermarket", "Spencer's", "Nature's Basket", "Grofers",
            "JioMart", "Swiggy Instamart", "Dunzo",
        ],
        "keywords": [
            "grocery", "vegetables", "fruits", "milk", "eggs", "rice", "dal",
            "atta", "oil", "sabzi", "masala", "supermarket", "provisions",
        ],
        "amount_range": (200, 3000),
        "is_essential": True,
    },
    "Transport": {
        "merchants": [
            "Ola", "Uber", "Rapido", "InDrive", "BMTC", "KSRTC", "IRCTC",
            "Indian Railways", "Namma Metro", "Metro Rail", "HP Petrol",
            "Indian Oil", "Shell", "auto", "rickshaw",
        ],
        "keywords": [
            "cab", "ride", "taxi", "bus", "train", "metro", "fuel", "petrol",
            "diesel", "auto", "rickshaw", "travel", "commute", "fare", "toll",
            "parking", "rapido", "ola", "uber",
        ],
        "amount_range": (30, 2000),
        "is_essential": True,
    },
    "Bills": {
        "merchants": [
            "BESCOM", "BWSSB", "Airtel", "Jio", "Vi Vodafone", "BSNL",
            "Tata Sky", "Hathway", "ACT Fibernet", "LIC Premium",
            "BBMP", "Property Tax", "Gas Bill",
        ],
        "keywords": [
            "electricity", "bill", "recharge", "mobile", "broadband", "internet",
            "cable", "dth", "insurance", "premium", "emi", "rent", "maintenance",
            "postpaid", "prepaid", "utility", "water", "gas",
        ],
        "amount_range": (100, 5000),
        "is_essential": True,
    },
    "Shopping": {
        "merchants": [
            "Amazon", "Flipkart", "Myntra", "Meesho", "Nykaa", "Ajio",
            "Westside", "Pantaloons", "H&M", "Zara", "Max Fashion",
            "Lifestyle", "Shoppers Stop",
        ],
        "keywords": [
            "shopping", "clothes", "dress", "shirt", "shoes", "bag", "watch",
            "gadget", "electronics", "phone", "laptop", "order", "purchase",
            "fashion", "apparel", "footwear", "amazon", "flipkart",
        ],
        "amount_range": (200, 8000),
        "is_essential": False,
    },
    "Entertainment": {
        "merchants": [
            "BookMyShow", "Netflix", "Amazon Prime", "Hotstar", "SonyLIV",
            "Spotify", "YouTube Premium", "Zee5", "JioSaavn", "Gaana",
            "PVR Cinemas", "INOX", "Lenskart",
        ],
        "keywords": [
            "movie", "cinema", "netflix", "prime", "subscription", "ott",
            "streaming", "concert", "show", "ticket", "game", "gaming",
            "entertainment", "hotstar", "spotify", "music",
        ],
        "amount_range": (100, 1500),
        "is_essential": False,
    },
    "Healthcare": {
        "merchants": [
            "Apollo Pharmacy", "MedPlus", "1mg", "PharmEasy", "Practo",
            "Netmeds", "Fortis Hospital", "Manipal Hospitals", "Columbia Asia",
            "Narayana Health", "Medanta",
        ],
        "keywords": [
            "medicine", "pharmacy", "doctor", "hospital", "clinic", "health",
            "medical", "consultation", "test", "pathology", "lab", "prescription",
            "tablet", "capsule", "syrup", "dental", "eye",
        ],
        "amount_range": (50, 5000),
        "is_essential": True,
    },
    "Education": {
        "merchants": [
            "Udemy", "Coursera", "BYJU'S", "Unacademy", "Scaler Academy",
            "GeeksforGeeks", "LeetCode Premium", "Simplilearn", "UpGrad",
            "Khan Academy", "edX", "PW (Physics Wallah)",
        ],
        "keywords": [
            "course", "learning", "education", "class", "tutorial", "study",
            "exam", "certification", "training", "workshop", "udemy",
            "coursera", "book", "notes", "fees",
        ],
        "amount_range": (100, 10000),
        "is_essential": True,
    },
    "Travel": {
        "merchants": [
            "MakeMyTrip", "Goibibo", "EaseMyTrip", "Cleartrip", "Yatra",
            "OYO Rooms", "Treebo Hotels", "FabHotels", "IndiGo", "Air India",
            "SpiceJet", "Vistara", "Airbnb",
        ],
        "keywords": [
            "flight", "hotel", "trip", "travel", "holiday", "vacation",
            "booking", "resort", "tour", "oyo", "airbnb", "hostel",
            "makemytrip", "goibibo", "cleartrip", "yatra",
        ],
        "amount_range": (500, 20000),
        "is_essential": False,
    },
    "Others": {
        "merchants": [
            "ATM Withdrawal", "Bank Transfer", "PayTM", "Google Pay",
            "PhonePe", "Gift", "Donation", "Unknown", "Miscellaneous",
        ],
        "keywords": [
            "atm", "withdrawal", "transfer", "cash", "gift", "donation",
            "miscellaneous", "other", "paytm", "gpay", "phonepay",
        ],
        "amount_range": (50, 5000),
        "is_essential": False,
    },
}

PAYMENT_MODES = ["UPI", "UPI", "UPI", "Card", "Cash", "Net Banking"]

CITIES = [
    "Bengaluru", "Mumbai", "Delhi", "Pune", "Hyderabad",
    "Chennai", "Hubli", "Kolkata", "Ahmedabad", "Jaipur",
]

OCCUPATIONS = [
    "Software Engineer", "Product Manager", "Data Analyst", "Marketing Executive",
    "Sales Manager", "Doctor", "Teacher", "Student", "Business Owner", "Freelancer",
    "HR Manager", "Finance Analyst", "Graphic Designer", "Content Writer",
]

INCOME_RANGES = [(25000, 40000), (40000, 75000), (75000, 120000), (120000, 200000)]

PERSONALITY_WEIGHTS = {
    "Balanced":  {"Food": 0.20, "Groceries": 0.12, "Transport": 0.10, "Bills": 0.15,
                  "Shopping": 0.10, "Entertainment": 0.08, "Healthcare": 0.05,
                  "Education": 0.08, "Travel": 0.07, "Others": 0.05},
    "Impulsive": {"Food": 0.30, "Groceries": 0.08, "Transport": 0.12, "Bills": 0.10,
                  "Shopping": 0.18, "Entertainment": 0.15, "Healthcare": 0.02,
                  "Education": 0.02, "Travel": 0.02, "Others": 0.01},
    "Saver":     {"Food": 0.15, "Groceries": 0.20, "Transport": 0.08, "Bills": 0.20,
                  "Shopping": 0.05, "Entertainment": 0.04, "Healthcare": 0.10,
                  "Education": 0.12, "Travel": 0.02, "Others": 0.04},
    "Luxury":    {"Food": 0.20, "Groceries": 0.05, "Transport": 0.10, "Bills": 0.08,
                  "Shopping": 0.25, "Entertainment": 0.12, "Healthcare": 0.05,
                  "Education": 0.05, "Travel": 0.08, "Others": 0.02},
}


def make_description(merchant: str, category: str, amount: float) -> str:
    """Generate a realistic SMS/description string for a transaction."""
    templates = [
        f"{merchant} payment",
        f"Payment at {merchant}",
        f"{merchant} order",
        f"Purchase from {merchant}",
        f"{merchant}",
        f"{merchant} - {random.choice(CATEGORIES[category]['keywords'])}",
        f"Spent at {merchant}",
        f"{merchant} debit",
    ]
    return random.choice(templates)


def generate_sms(merchant: str, amount: float, account_suffix: str) -> str:
    """Generate a realistic Indian bank SMS for training the SMS parser."""
    bank_formats = [
        f"A/c XX{account_suffix} debited by Rs.{amount:.0f} on {date.today().strftime('%d-%b-%y')} {merchant[:15]}.Avl bal Rs.{random.randint(5000,50000)}",
        f"Your SBI A/c XX{account_suffix} is debited by INR {amount:.2f} on {date.today().strftime('%d/%m/%y')} at {merchant[:20]}",
        f"HDFC Bank: Rs {amount:.2f} debited from A/C XX{account_suffix} at {merchant[:15]}",
        f"Alert: INR {amount:.0f} spent on {merchant[:15]} via UPI. Avl Bal: Rs.{random.randint(3000,40000)}",
        f"Axis Bank: Debit of Rs.{amount:.2f} from Acct XX{account_suffix}. {merchant[:20]}. Available Balance Rs.{random.randint(2000,35000)}",
    ]
    return random.choice(bank_formats)


def generate_dataset(n_users: int = 50, months: int = 6) -> list[dict]:
    """Generate synthetic transaction records for n_users over past months months."""
    records = []
    today = date.today()
    personalities = list(PERSONALITY_WEIGHTS.keys())

    for user_id in range(1, n_users + 1):
        rng = random.Random(user_id * SEED)
        personality = rng.choice(personalities)
        income_range = rng.choice(INCOME_RANGES)
        monthly_income = rng.randint(*income_range)
        city = rng.choice(CITIES)
        occupation = rng.choice(OCCUPATIONS)
        account_suffix = f"{rng.randint(1000, 9999)}"
        weights = PERSONALITY_WEIGHTS[personality]

        # Transactions per month varies by personality
        monthly_txn_counts = {
            "Balanced": (40, 55),
            "Impulsive": (60, 85),
            "Saver": (25, 40),
            "Luxury": (30, 50),
        }
        lo, hi = monthly_txn_counts[personality]

        for month_offset in range(months, 0, -1):
            # Calculate month start/end
            year  = today.year
            month = today.month - month_offset
            while month <= 0:
                month += 12
                year -= 1
            import calendar
            days_in_month = calendar.monthrange(year, month)[1]
            month_start = date(year, month, 1)

            expense_ratio = {"Balanced": 0.70, "Impulsive": 0.88, "Saver": 0.45, "Luxury": 0.95}[personality]
            monthly_budget = monthly_income * expense_ratio

            n_txn = rng.randint(lo, hi)

            for _ in range(n_txn):
                category = rng.choices(list(weights.keys()), weights=list(weights.values()), k=1)[0]
                cat_info = CATEGORIES[category]

                lo_amt, hi_amt = cat_info["amount_range"]
                base = (monthly_budget * weights[category]) / max(1, n_txn * weights[category])
                amount = max(10.0, round(rng.gauss(base, base * 0.30), 2))
                amount = max(lo_amt * 0.5, min(amount, hi_amt * 1.5))

                merchant = rng.choice(cat_info["merchants"])
                description = make_description(merchant, category, amount)
                txn_date = month_start + timedelta(days=rng.randint(0, days_in_month - 1))

                records.append({
                    "user_id": user_id,
                    "personality": personality,
                    "occupation": occupation,
                    "city": city,
                    "monthly_income": monthly_income,
                    "date": txn_date.isoformat(),
                    "amount": round(amount, 2),
                    "merchant": merchant,
                    "description": description,
                    "category": category,
                    "is_essential": cat_info["is_essential"],
                    "payment_mode": rng.choice(PAYMENT_MODES),
                    "sms_text": generate_sms(merchant, amount, account_suffix),
                })

    return records


def save_csv(records: list[dict], path: Path) -> None:
    """Write records to CSV."""
    if not records:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=records[0].keys())
        writer.writeheader()
        writer.writerows(records)


if __name__ == "__main__":
    print("⚙  Generating synthetic dataset...")
    records = generate_dataset(n_users=50, months=6)
    save_csv(records, OUTPUT_FILE)

    # Print summary
    from collections import Counter
    cats = Counter(r["category"] for r in records)
    personalities = Counter(r["personality"] for r in records)

    print(f"\n✓  {len(records):,} transactions generated → {OUTPUT_FILE}")
    print(f"\nCategory distribution:")
    for cat, count in sorted(cats.items(), key=lambda x: -x[1]):
        pct = count / len(records) * 100
        print(f"  {cat:<15}: {count:>5} ({pct:.1f}%)")
    print(f"\nPersonality distribution (users):")
    user_personalities = {}
    for r in records:
        user_personalities[r["user_id"]] = r["personality"]
    p_counts = Counter(user_personalities.values())
    for p, c in p_counts.items():
        print(f"  {p:<12}: {c} users")
