"""Profile routes — view and update user account settings."""

from flask import Blueprint, render_template, redirect, url_for, flash
from flask_login import login_required, current_user
from flask_wtf import FlaskForm
from wtforms import StringField, FloatField, IntegerField, SelectField, PasswordField
from wtforms.validators import Optional, Length, NumberRange, Email, EqualTo
from app.extensions import db

profile_bp = Blueprint("profile", __name__)

AVATAR_COLORS = [
    "#6C63FF", "#22C55E", "#EF4444", "#F59E0B",
    "#3B82F6", "#8B5CF6", "#EC4899", "#14B8A6",
    "#F97316", "#06B6D4",
]

CITIES = [
    "Bengaluru", "Mumbai", "Delhi", "Pune", "Hyderabad",
    "Chennai", "Hubli", "Kolkata", "Ahmedabad", "Jaipur", "Other",
]


class ProfileForm(FlaskForm):
    full_name      = StringField("Full Name",    validators=[Optional(), Length(2, 120)])
    email          = StringField("Email",        validators=[Optional(), Email()])
    age            = IntegerField("Age",         validators=[Optional(), NumberRange(16, 100)])
    occupation     = StringField("Occupation",   validators=[Optional(), Length(2, 120)])
    city           = SelectField("City",         choices=[(c, c) for c in CITIES], validators=[Optional()])
    monthly_income = FloatField("Monthly Income (₹)", validators=[Optional(), NumberRange(min=0)])
    avatar_color   = SelectField("Avatar Color", choices=[(c, c) for c in AVATAR_COLORS], validators=[Optional()])


class ChangePasswordForm(FlaskForm):
    current_password = PasswordField("Current Password", validators=[Optional()])
    new_password     = PasswordField("New Password",     validators=[Optional(), Length(8, 128)])
    confirm_password = PasswordField("Confirm",          validators=[Optional(), EqualTo("new_password", "Passwords must match")])


@profile_bp.route("/profile", methods=["GET", "POST"])
@login_required
def index():
    form   = ProfileForm(obj=current_user)
    pwform = ChangePasswordForm()

    if form.validate_on_submit():
        current_user.full_name      = form.full_name.data or current_user.full_name
        current_user.age            = form.age.data
        current_user.occupation     = form.occupation.data or current_user.occupation
        current_user.city           = form.city.data
        current_user.monthly_income = form.monthly_income.data or current_user.monthly_income
        current_user.avatar_color   = form.avatar_color.data
        db.session.commit()
        flash("Profile updated successfully.", "success")
        return redirect(url_for("profile.index"))

    from app.models.transaction import Transaction
    from app.models.behavior import BehaviorProfile
    txn_count = Transaction.query.filter_by(user_id=current_user.id).count()
    behavior  = BehaviorProfile.query.filter_by(user_id=current_user.id).first()

    return render_template("profile/index.html",
                           form=form, pwform=pwform,
                           txn_count=txn_count, behavior=behavior,
                           avatar_colors=AVATAR_COLORS)


@profile_bp.route("/profile/change-password", methods=["POST"])
@login_required
def change_password():
    pwform = ChangePasswordForm()
    if pwform.validate_on_submit():
        if not current_user.check_password(pwform.current_password.data):
            flash("Current password is incorrect.", "danger")
        elif pwform.new_password.data:
            current_user.set_password(pwform.new_password.data)
            db.session.commit()
            flash("Password changed successfully.", "success")
    return redirect(url_for("profile.index"))
