from functools import wraps
from urllib.parse import urljoin, urlparse

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from app import db
from app.forms import LoginForm, RegistrationForm, ResetPasswordForm
from app.models import User

bp = Blueprint("auth", __name__, url_prefix="/auth")


def _is_safe_redirect_target(target):
    host_url = urlparse(request.host_url)
    redirect_url = urlparse(urljoin(request.host_url, target))
    return redirect_url.scheme in {"http", "https"} and host_url.netloc == redirect_url.netloc


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        admin_email = current_app.config.get("ADMIN_EMAIL", "")
        if not admin_email or current_user.email != admin_email:
            abort(403)
        return view(*args, **kwargs)

    return wrapped


@bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("blog.index"))

    form = RegistrationForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        if email == current_app.config.get("ADMIN_EMAIL"):
            flash("The administrator account must be created by the site operator.", "error")
            return render_template("auth/register.html", form=form)

        user = User(email=email)
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        login_user(user)
        flash("Your account is ready. Welcome!", "success")
        return redirect(url_for("blog.index"))
    return render_template("auth/register.html", form=form)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("blog.index"))

    form = LoginForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = User.query.filter_by(email=email).first()
        if user is None or not user.is_active or not user.check_password(form.password.data):
            flash("Invalid email or password.", "error")
        else:
            login_user(user)
            flash("You are now logged in.", "success")
            next_url = request.args.get("next")
            if next_url and _is_safe_redirect_target(next_url):
                return redirect(next_url)
            return redirect(url_for("blog.index"))
    return render_template("auth/login.html", form=form)


@bp.route("/logout", methods=["POST"])
def logout():
    if current_user.is_authenticated:
        logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("blog.index"))


@bp.route("/admin/users")
@admin_required
def admin_users():
    users = User.query.order_by(User.email).all()
    return render_template("auth/admin_users.html", users=users)


@bp.route("/admin/users/<int:user_id>/toggle", methods=["POST"])
@admin_required
def toggle_user(user_id):
    user = db.get_or_404(User, user_id)
    if user.email == current_app.config.get("ADMIN_EMAIL"):
        flash("The configured administrator account cannot be disabled.", "error")
    else:
        user.is_active = not user.is_active
        db.session.commit()
        state = "enabled" if user.is_active else "disabled"
        flash(f"Account for {user.email} has been {state}.", "success")
    return redirect(url_for("auth.admin_users"))


@bp.route("/admin/users/<int:user_id>/reset-password", methods=["GET", "POST"])
@admin_required
def admin_reset_password(user_id):
    user = db.get_or_404(User, user_id)
    form = ResetPasswordForm()
    if form.validate_on_submit():
        user.set_password(form.new_password.data)
        db.session.commit()
        flash(f"Password reset for {user.email}.", "success")
        return redirect(url_for("auth.admin_users"))
    return render_template("auth/reset_password.html", form=form)


@bp.route("/password/reset", methods=["GET", "POST"])
@login_required
def reset_password():
    form = ResetPasswordForm()
    if form.validate_on_submit():
        current_user.set_password(form.new_password.data)
        db.session.commit()
        flash("Your password has been reset.", "success")
        return redirect(url_for("blog.index"))
    return render_template("auth/reset_password.html", form=form)
