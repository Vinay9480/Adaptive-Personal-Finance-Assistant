"""Budget model — monthly spending limits per category per user."""

from app.extensions import db


class Budget(db.Model):
    """Per-user, per-category monthly budget."""

    __tablename__ = "budgets"
    __table_args__ = (
        db.UniqueConstraint("user_id", "category_id", "month", "year", name="uq_budget"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id"), nullable=False)
    month = db.Column(db.Integer, nullable=False)
    year = db.Column(db.Integer, nullable=False)
    budgeted_amount = db.Column(db.Float, nullable=False)
    spent_amount = db.Column(db.Float, default=0.0)

    @property
    def utilization_pct(self):
        """Return percentage of budget spent (0–100+)."""
        if self.budgeted_amount == 0:
            return 0
        return round((self.spent_amount / self.budgeted_amount) * 100, 1)

    @property
    def remaining(self):
        """Return amount remaining in budget (can be negative)."""
        return self.budgeted_amount - self.spent_amount

    def __repr__(self):
        return f"<Budget user={self.user_id} cat={self.category_id} {self.month}/{self.year}>"
