"""Authentication routes — register, login, logout, onboarding wizard."""

from datetime import datetime
from flask import Blueprint, render_template, redirect, url_for, flash, request, session
from flask_login import login_user, logout_user, login_required, current_user
from wtforms import StringField, PasswordField, IntegerField, FloatField, SelectField
from wtforms.validators import DataRequired, Email, Length, EqualTo, Optional, NumberRange
from flask_wtf import FlaskForm

from app.extensions import db, bcrypt
from app.models.user import User

auth_bp = Blueprint("auth", __name__)


# ── Forms ──────────────────────────────────────────────────────────────────────

class RegisterForm(FlaskForm):
    """New user registration form."""
    full_name = StringField("Full Name", validators=[DataRequired(), Length(2, 120)])
    email = StringField("Email", validators=[DataRequired(), Email()])
    password = PasswordField("Password", validators=[DataRequired(), Length(8, 128)])
    confirm = PasswordField("Confirm Password", validators=[DataRequired(), EqualTo("password", message="Passwords must match")])


class LoginForm(FlaskForm):
    """User login form."""
    email = StringField("Email", validators=[DataRequired(), Email()])
    password = PasswordField("Password", validators=[DataRequired()])


class OnboardingStep1Form(FlaskForm):
    """Onboarding step 1 — basic personal info."""
    age = IntegerField("Age", validators=[DataRequired(), NumberRange(16, 100)])
    occupation = StringField("Occupation", validators=[DataRequired(), Length(2, 120)])


class OnboardingStep2Form(FlaskForm):
    """Onboarding step 2 — location and income."""
    city = SelectField("City", choices=[
        ("Bengaluru", "Bengaluru"), ("Mumbai", "Mumbai"), ("Delhi", "Delhi"),
        ("Pune", "Pune"), ("Hyderabad", "Hyderabad"), ("Chennai", "Chennai"),
        ("Hubli", "Hubli"), ("Kolkata", "Kolkata"), ("Ahmedabad", "Ahmedabad"),
        ("Jaipur", "Jaipur"), ("Other", "Other"),
    ], validators=[DataRequired()])
    monthly_income = FloatField("Monthly Income (₹)", validators=[DataRequired(), NumberRange(min=0)])


# ── Routes ─────────────────────────────────────────────────────────────────────

@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """Handle new user registration."""
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    form = RegisterForm()
    if form.validate_on_submit():
        if User.query.filter_by(email=form.email.data.lower()).first():
            flash("An account with that email already exists.", "danger")
            return render_template("auth/register.html", form=form)

        user = User(
            email=form.email.data.lower(),
            full_name=form.full_name.data.strip(),
        )
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()

        login_user(user)
        flash(f"Welcome to FinanceIQ, {user.display_name}! Let's get you set up.", "success")
        return redirect(url_for("auth.onboarding", step=1))

    return render_template("auth/register.html", form=form)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Handle user login."""
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data.lower()).first()
        if user and user.check_password(form.password.data):
            login_user(user, remember=True)
            user.update_last_login()
            flash(f"Welcome back, {user.display_name}! 👋", "success")
            next_page = request.args.get("next")
            if not user.onboarding_complete:
                return redirect(url_for("auth.onboarding", step=1))
            return redirect(next_page or url_for("dashboard.index"))
        flash("Invalid email or password. Please try again.", "danger")

    return render_template("auth/login.html", form=form)


@auth_bp.route("/logout")
@login_required
def logout():
    """Log the user out and redirect to login."""
    logout_user()
    flash("You've been logged out successfully.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.route("/onboarding/<int:step>", methods=["GET", "POST"])
@login_required
def onboarding(step):
    """Multi-step onboarding wizard — 2 steps collecting profile data."""
    if step == 1:
        form = OnboardingStep1Form()
        if form.validate_on_submit():
            current_user.age = form.age.data
            current_user.occupation = form.occupation.data
            db.session.commit()
            return redirect(url_for("auth.onboarding", step=2))
        return render_template("auth/onboarding.html", form=form, step=1, total=2)

    elif step == 2:
        form = OnboardingStep2Form()
        if form.validate_on_submit():
            current_user.city = form.city.data
            current_user.monthly_income = form.monthly_income.data
            current_user.onboarding_complete = True
            db.session.commit()
            flash("Profile complete! Your dashboard is ready.", "success")
            return redirect(url_for("dashboard.index"))
        return render_template("auth/onboarding.html", form=form, step=2, total=2)

    return redirect(url_for("dashboard.index"))
