"""Model package — import all models so SQLAlchemy can discover them for db.create_all()."""

from app.models.user import User
from app.models.transaction import Transaction
from app.models.category import Category, MerchantDictionary
from app.models.budget import Budget
from app.models.goal import SavingsGoal
from app.models.behavior import BehaviorProfile
from app.models.recommendation import Recommendation
from app.models.anomaly import AnomalyLog
from app.models.report import MonthlyReport, SMSParseLog

__all__ = [
    "User", "Transaction", "Category", "MerchantDictionary",
    "Budget", "SavingsGoal", "BehaviorProfile", "Recommendation",
    "AnomalyLog", "MonthlyReport", "SMSParseLog",
]
