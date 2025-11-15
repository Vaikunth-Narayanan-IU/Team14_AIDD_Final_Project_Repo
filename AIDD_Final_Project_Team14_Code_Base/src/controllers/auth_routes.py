from urllib.parse import urlparse, urljoin

from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user

from ..extensions import bcrypt, db
from ..forms.auth_forms import LoginForm, RegistrationForm
from ..models.user import User

auth_bp = Blueprint("auth", __name__)


def _next_redirect(default_endpoint: str = "home"):
    """Return a safe redirect target based on ?next=."""
    next_url = request.args.get("next")
    if not next_url:
        return url_for(default_endpoint)
    test_url = urlparse(urljoin(request.host_url, next_url))
    if test_url.scheme in ("http", "https") and test_url.netloc == urlparse(request.host_url).netloc:
        return test_url.path + (f"?{test_url.query}" if test_url.query else "")
    return url_for(default_endpoint)


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        flash("You are already signed in.", "info")
        return redirect(_next_redirect("home"))

    form = RegistrationForm()
    if form.validate_on_submit():
        user = User(
            name=form.name.data.strip(),
            email=form.email.data,
            role=form.role.data,
        )
        user.password_hash = bcrypt.generate_password_hash(form.password.data).decode("utf-8")
        db.session.add(user)
        db.session.commit()
        login_user(user)
        flash("Account created successfully.", "success")
        return redirect(_next_redirect("home"))
    return render_template("register.html", form=form)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("home"))

    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if not user or not bcrypt.check_password_hash(user.password_hash, form.password.data):
            flash("Invalid email or password.", "danger")
        else:
            login_user(user, remember=form.remember_me.data)
            flash("Welcome back!", "success")
            return redirect(_next_redirect())
    return render_template("login.html", form=form)


@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Signed out successfully.", "info")
    return redirect(url_for("home"))
