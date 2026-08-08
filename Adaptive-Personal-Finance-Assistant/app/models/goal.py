"""SavingsGoal model — tracks user financial goals."""

from datetime import datetime
from app.extensions import db


class SavingsGoal(db.Model):
    """A financial target the user is saving toward."""

    __tablename__ = "savings_goals"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    goal_name = db.Column(db.String(200), nullable=False)
    target_amount = db.Column(db.Float, nullable=False)
    saved_amount = db.Column(db.Float, default=0.0)
    monthly_target = db.Column(db.Float)
    deadline = db.Column(db.Date)
    is_achieved = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    @property
    def progress_pct(self):
        """Return completion percentage (0–100)."""
        if self.target_amount == 0:
            return 0
        return min(round((self.saved_amount / self.target_amount) * 100, 1), 100)

    @property
    def remaining(self):
        """Return amount still needed to reach the goal."""
        return max(self.target_amount - self.saved_amount, 0)

    def __repr__(self):
        return f"<Goal '{self.goal_name}' {self.progress_pct}%>"
