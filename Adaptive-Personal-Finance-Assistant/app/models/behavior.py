"""BehaviorProfile model — stores ML-computed spending personality scores."""

from datetime import datetime
from app.extensions import db


class BehaviorProfile(db.Model):
    """ML-derived spending personality and score breakdown for a user."""

    __tablename__ = "behavior_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)
    personality_type = db.Column(db.String(20))  # Saver | Balanced | Impulsive | Luxury
    savings_score = db.Column(db.Float, default=0.0)
    risk_score = db.Column(db.Float, default=0.0)
    luxury_score = db.Column(db.Float, default=0.0)
    impulse_score = db.Column(db.Float, default=0.0)
    discipline_score = db.Column(db.Float, default=0.0)
    health_score = db.Column(db.Float, default=0.0)  # 0–100 financial health score
    last_updated = db.Column(db.DateTime, default=datetime.utcnow)

    PERSONALITY_META = {
        "Saver": {
            "icon": "🐷",
            "color": "#22C55E",
            "description": "You prioritize saving over spending. Your disciplined approach to finances sets you apart.",
        },
        "Balanced": {
            "icon": "⚖️",
            "color": "#6C63FF",
            "description": "You maintain a healthy balance between spending and saving across all categories.",
        },
        "Impulsive": {
            "icon": "⚡",
            "color": "#F59E0B",
            "description": "You tend to make frequent small purchases, especially on weekends and late nights.",
        },
        "Luxury": {
            "icon": "💎",
            "color": "#EF4444",
            "description": "You prefer high-value experiences and products. Your per-transaction spending is above average.",
        },
    }

    @property
    def meta(self):
        """Return icon, color, and description for the personality type."""
        return self.PERSONALITY_META.get(self.personality_type, {
            "icon": "📊", "color": "#475569", "description": "Profile being computed..."
        })

    def __repr__(self):
        return f"<BehaviorProfile user={self.user_id} type={self.personality_type}>"
