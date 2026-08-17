"""Administrator-only operator account management."""

from __future__ import annotations

from functools import wraps
from typing import Any, Callable, TypeVar, cast

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db
from models import User

users_bp = Blueprint("users", __name__, url_prefix="/users")
F = TypeVar("F", bound=Callable[..., Any])


def admin_required(view: F) -> F:
    """Require an authenticated administrator."""

    @wraps(view)
    @login_required
    def wrapped(*args: Any, **kwargs: Any):
        if not current_user.is_admin:
            abort(403)
        return view(*args, **kwargs)

    return cast(F, wrapped)


@users_bp.get("/")
@admin_required
def index():
    users = User.query.order_by(User.username).all()
    return render_template("users/index.html", users=users)


@users_bp.route("/new", methods=["GET", "POST"])
@admin_required
def create():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirmation = request.form.get("password_confirmation", "")
        if not username:
            flash("Username is required.", "danger")
        elif User.query.filter_by(username=username).first():
            flash("Username already exists.", "danger")
        elif not password:
            flash("Password cannot be empty.", "danger")
        elif password != confirmation:
            flash("Passwords do not match.", "danger")
        else:
            user = User(
                username=username,
                is_admin=request.form.get("is_admin") == "on",
                is_active_account=True,
            )
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            flash(f"Created user {username}.", "success")
            return redirect(url_for("users.index"))
    return render_template("users/form.html", user=None)


@users_bp.route("/<int:user_id>/edit", methods=["GET", "POST"])
@admin_required
def edit(user_id: int):
    user = db.get_or_404(User, user_id)
    if request.method == "POST":
        password = request.form.get("password", "")
        confirmation = request.form.get("password_confirmation", "")
        active = request.form.get("is_active") == "on"
        admin = request.form.get("is_admin") == "on"

        if password and password != confirmation:
            flash("Passwords do not match.", "danger")
            return render_template("users/form.html", user=user)
        if user.id == current_user.id and (not active or not admin):
            flash("You cannot deactivate or remove administrator access from yourself.", "danger")
            return render_template("users/form.html", user=user)
        if user.is_admin and user.is_active and (not admin or not active):
            other_admins = User.query.filter(
                User.id != user.id,
                User.is_admin.is_(True),
                User.is_active_account.is_(True),
            ).count()
            if other_admins == 0:
                flash("At least one active administrator is required.", "danger")
                return render_template("users/form.html", user=user)

        user.is_active_account = active
        user.is_admin = admin
        if password:
            user.set_password(password)
        db.session.commit()
        flash(f"Updated user {user.username}.", "success")
        return redirect(url_for("users.index"))
    return render_template("users/form.html", user=user)
