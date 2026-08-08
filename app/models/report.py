"""MonthlyReport and SMSParseLog models."""

from datetime import datetime
from app.extensions import db


class MonthlyReport(db.Model):
    """Auto-generated monthly financial summary PDF for a user."""

    __tablename__ = "monthly_reports"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    month = db.Column(db.Integer, nullable=False)
    year = db.Column(db.Integer, nullable=False)
    total_income = db.Column(db.Float, default=0.0)
    total_expense = db.Column(db.Float, default=0.0)
    savings = db.Column(db.Float, default=0.0)
    savings_rate = db.Column(db.Float, default=0.0)
    pdf_path = db.Column(db.String(500))
    generated_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<MonthlyReport user={self.user_id} {self.month}/{self.year}>"


class SMSParseLog(db.Model):
    """Log of every SMS message submitted to the parser, whether successful or not."""

    __tablename__ = "sms_parse_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    raw_sms = db.Column(db.Text, nullable=False)
    parsed_amount = db.Column(db.Float)
    parsed_merchant = db.Column(db.String(200))
    parsed_date = db.Column(db.Date)
    parsed_category = db.Column(db.String(100))
    bank_detected = db.Column(db.String(50))
    parse_status = db.Column(db.String(30))  # success | failed | skipped_income
    transaction_id = db.Column(db.Integer, db.ForeignKey("transactions.id"), nullable=True)
    parsed_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<SMSParseLog status={self.parse_status} bank={self.bank_detected}>"
