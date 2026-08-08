"""User model — stores account and profile data for each registered user."""

import random
from datetime import datetime, timezone
from flask_login import UserMixin
from app.extensions import db, login_manager


# Palette of avatar background colors (indigo shades + complementary)
AVATAR_COLORS = [
    "#6C63FF", "#F59E0B", "#22C55E", "#EF4444",
    "#3B82F6", "#8B5CF6", "#EC4899", "#14B8A6",
    "#F97316", "#06B6D4",
]


class User(UserMixin, db.Model):
    """Registered user account with profile and finance settings."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    full_name = db.Column(db.String(120))
    age = db.Column(db.Integer)
    occupation = db.Column(db.String(120))
    city = db.Column(db.String(100))
    monthly_income = db.Column(db.Float, default=0.0)
    currency = db.Column(db.String(10), default="INR")
    avatar_color = db.Column(db.String(10), default=lambda: random.choice(AVATAR_COLORS))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    onboarding_complete = db.Column(db.Boolean, default=False)

    # Relationships (populated in later phases)
    transactions = db.relationship("Transaction", backref="user", lazy="dynamic", cascade="all, delete-orphan")
    budgets = db.relationship("Budget", backref="user", lazy="dynamic", cascade="all, delete-orphan")
    savings_goals = db.relationship("SavingsGoal", backref="user", lazy="dynamic", cascade="all, delete-orphan")
    recommendations = db.relationship("Recommendation", backref="user", lazy="dynamic", cascade="all, delete-orphan")
    anomaly_logs = db.relationship("AnomalyLog", backref="user", lazy="dynamic", cascade="all, delete-orphan")
    monthly_reports = db.relationship("MonthlyReport", backref="user", lazy="dynamic", cascade="all, delete-orphan")
    sms_parse_logs = db.relationship("SMSParseLog", backref="user", lazy="dynamic", cascade="all, delete-orphan")
    behavior_profile = db.relationship("BehaviorProfile", backref="user", uselist=False, cascade="all, delete-orphan")

    def set_password(self, password):
        """Hash and store the user's password using bcrypt."""
        from app.extensions import bcrypt
        self.password_hash = bcrypt.generate_password_hash(password).decode("utf-8")

    def check_password(self, password):
        """Return True if the supplied password matches the stored hash."""
        from app.extensions import bcrypt
        return bcrypt.check_password_hash(self.password_hash, password)

    @property
    def initials(self):
        """Return up to two initials from the user's full name or email."""
        if self.full_name:
            parts = self.full_name.strip().split()
            if len(parts) >= 2:
                return (parts[0][0] + parts[-1][0]).upper()
            return parts[0][:2].upper()
        return self.email[:2].upper()

    @property
    def display_name(self):
        """Return first name if available, else email prefix."""
        if self.full_name:
            return self.full_name.split()[0]
        return self.email.split("@")[0]

    @property
    def profile_completeness(self):
        """Return 0–100 indicating how complete the profile is."""
        fields = [self.full_name, self.age, self.occupation, self.city, self.monthly_income]
        filled = sum(1 for f in fields if f)
        return int((filled / len(fields)) * 100)

    def update_last_login(self):
        """Stamp last_login with current UTC time."""
        self.last_login = datetime.now(timezone.utc).replace(tzinfo=None)
        db.session.commit()

    def __repr__(self):
        return f"<User {self.email}>"


@login_manager.user_loader
def load_user(user_id):
    """Flask-Login callback to reload the user from session."""
    return db.session.get(User, int(user_id))
