"""AnomalyLog model — records flagged unusual transactions."""

from datetime import datetime
from app.extensions import db


class AnomalyLog(db.Model):
    """Log entry for a transaction flagged by the Isolation Forest anomaly detector."""

    __tablename__ = "anomaly_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    transaction_id = db.Column(db.Integer, db.ForeignKey("transactions.id"), nullable=False)
    risk_score = db.Column(db.Float, nullable=False)
    reason = db.Column(db.Text)
    flagged_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_reviewed = db.Column(db.Boolean, default=False)

    @property
    def risk_level(self):
        """Return High / Medium / Normal based on risk_score."""
        if self.risk_score > 0.8:
            return "High"
        elif self.risk_score >= 0.5:
            return "Medium"
        return "Normal"

    @property
    def risk_color(self):
        """Return Bootstrap color class for the risk badge."""
        return {"High": "danger", "Medium": "warning", "Normal": "success"}[self.risk_level]

    def __repr__(self):
        return f"<AnomalyLog txn={self.transaction_id} risk={self.risk_score}>"
