"""
init_db.py — Run this once to create all tables and seed demo data.

Usage:
    python init_db.py           # full seed
    python init_db.py --reset   # drop all tables first, then re-seed
    python init_db.py --check   # print table counts without modifying anything
"""

import sys
import os
import argparse
from datetime import date

# Make sure we can import from project root
sys.path.insert(0, os.path.dirname(__file__))

from app import create_app
from app.extensions import db


def check_db(app):
    """Print row counts for every table."""
    with app.app_context():
        from sqlalchemy import inspect, text
        tables = inspect(db.engine).get_table_names()
        print("\n── Database Check ────────────────────────")
        for table in sorted(tables):
            result = db.session.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar()
            print(f"  {table:25s}: {result:>5} rows")
        print("──────────────────────────────────────────\n")


def reset_db(app):
    """Drop all tables and recreate them."""
    with app.app_context():
        print("⚠  Dropping all tables...")
        db.drop_all()
        print("✓  All tables dropped.")


def init_db(app):
    """Create all tables (idempotent — safe to run multiple times)."""
    with app.app_context():
        import app.models as _models  # noqa — registers all models
        db.create_all()
        print("✓  All 11 tables created / verified.")


def seed_db(app):
    """Run all seeders and print a summary."""
    with app.app_context():
        from app.services.seed_service import run_all_seeds
        results = run_all_seeds(verbose=True)

        # Print demo credentials
        print("── Demo Accounts ─────────────────────────")
        creds = [
            ("⚖️  Balanced",  "demo@financeiq.com",  "demo123"),
            ("⚡ Impulsive", "riya@financeiq.com",   "demo123"),
            ("🐷 Saver",     "priya@financeiq.com",  "demo123"),
            ("💎 Luxury",    "arjun@financeiq.com",  "demo123"),
            ("🔧 Admin",     "admin@financeiq.com",  "admin123"),
        ]
        print(f"  {'Type':<15} {'Email':<25} {'Password'}")
        print(f"  {'-'*15} {'-'*25} {'-'*10}")
        for t, e, p in creds:
            print(f"  {t:<15} {e:<25} {p}")
        print("──────────────────────────────────────────\n")
        return results


def main():
    parser = argparse.ArgumentParser(description="FinanceIQ database initialiser")
    parser.add_argument("--reset", action="store_true", help="Drop all tables before seeding")
    parser.add_argument("--check", action="store_true", help="Only print table counts")
    args = parser.parse_args()

    app = create_app("development")

    if args.check:
        check_db(app)
        return

    if args.reset:
        reset_db(app)

    print("\n🚀 Initialising FinanceIQ database...\n")
    init_db(app)
    seed_db(app)
    check_db(app)
    print("✅  Database ready. Run: python run.py\n")


if __name__ == "__main__":
    main()
