"""Savings Goals routes."""

from datetime import date
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from flask_wtf import FlaskForm
from wtforms import StringField, FloatField, DateField
from wtforms.validators import DataRequired, NumberRange, Optional
from app.extensions import db

goals_bp = Blueprint("goals", __name__)


class GoalForm(FlaskForm):
    goal_name      = StringField("Goal Name",        validators=[DataRequired()])
    target_amount  = FloatField("Target Amount (₹)", validators=[DataRequired(), NumberRange(min=1)])
    saved_amount   = FloatField("Already Saved (₹)", validators=[Optional(), NumberRange(min=0)])
    monthly_target = FloatField("Monthly Saving Target (₹)", validators=[Optional(), NumberRange(min=0)])
    deadline       = DateField("Target Date",        validators=[Optional()])


@goals_bp.route("/goals")
@login_required
def index():
    from app.models.goal import SavingsGoal
    goals   = SavingsGoal.query.filter_by(user_id=current_user.id)\
                               .order_by(SavingsGoal.is_achieved, SavingsGoal.deadline).all()
    total_target = sum(g.target_amount for g in goals if not g.is_achieved)
    total_saved  = sum(g.saved_amount  for g in goals if not g.is_achieved)
    return render_template("goals/index.html", goals=goals,
                           total_target=total_target, total_saved=total_saved)


@goals_bp.route("/goals/add", methods=["GET", "POST"])
@login_required
def add():
    from app.models.goal import SavingsGoal
    form = GoalForm()
    if form.validate_on_submit():
        g = SavingsGoal(
            user_id=current_user.id,
            goal_name=form.goal_name.data,
            target_amount=form.target_amount.data,
            saved_amount=form.saved_amount.data or 0.0,
            monthly_target=form.monthly_target.data,
            deadline=form.deadline.data,
        )
        db.session.add(g)
        db.session.commit()
        flash(f"Goal '{g.goal_name}' created!", "success")
        return redirect(url_for("goals.index"))
    return render_template("goals/form.html", form=form, title="Add Goal")


@goals_bp.route("/goals/<int:goal_id>/contribute", methods=["POST"])
@login_required
def contribute(goal_id):
    from app.models.goal import SavingsGoal
    g      = SavingsGoal.query.filter_by(id=goal_id, user_id=current_user.id).first_or_404()
    amount = float(request.form.get("amount", 0))
    if amount > 0:
        g.saved_amount += amount
        if g.saved_amount >= g.target_amount:
            g.is_achieved = True
            flash(f"🎉 Goal '{g.goal_name}' achieved!", "success")
        else:
            flash(f"Added ₹{amount:,.0f} to '{g.goal_name}'. {g.progress_pct}% complete.", "success")
        db.session.commit()
    return redirect(url_for("goals.index"))


@goals_bp.route("/goals/<int:goal_id>/delete", methods=["POST"])
@login_required
def delete(goal_id):
    from app.models.goal import SavingsGoal
    g = SavingsGoal.query.filter_by(id=goal_id, user_id=current_user.id).first_or_404()
    db.session.delete(g)
    db.session.commit()
    flash("Goal deleted.", "info")
    return redirect(url_for("goals.index"))
