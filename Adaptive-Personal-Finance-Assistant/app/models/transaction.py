"""Transaction model — records every expense or income event for a user."""

from datetime import datetime
from app.extensions import db


class Transaction(db.Model):
    """A single financial transaction (expense or income)."""

    __tablename__ = "transactions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    date = db.Column(db.Date, nullable=False)
    amount = db.Column(db.Float, nullable=False)
    merchant = db.Column(db.String(200))
    description = db.Column(db.Text)
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id"))
    payment_mode = db.Column(db.String(50))   # UPI | Cash | Card | Net Banking
    source = db.Column(db.String(20), default="manual")  # manual | sms | csv
    is_anomaly = db.Column(db.Boolean, default=False)
    anomaly_score = db.Column(db.Float)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    anomaly_logs = db.relationship("AnomalyLog", backref="transaction", lazy="dynamic", cascade="all, delete-orphan")
    sms_parse_logs = db.relationship("SMSParseLog", backref="transaction", lazy="dynamic")

    def __repr__(self):
        return f"<Transaction ₹{self.amount} @ {self.merchant} on {self.date}>"
