from __future__ import annotations

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from ..extensions import db
from ..forms import LoginForm, RegisterForm
from ..models import User


bp = Blueprint("auth", __name__, url_prefix="/auth")


@bp.get("/login")
def login():
    if current_user.is_authenticated:
        return redirect(url_for("qsos.list_qsos"))
    form = LoginForm()
    return render_template("auth/login.html", form=form)


@bp.post("/login")
def login_post():
    if current_user.is_authenticated:
        return redirect(url_for("qsos.list_qsos"))
    form = LoginForm()
    if not form.validate_on_submit():
        return render_template("auth/login.html", form=form), 400

    user = User.query.filter_by(username=form.username.data).first()
    if user is None or not user.check_password(form.password.data):
        flash("Invalid credentials", "error")
        return render_template("auth/login.html", form=form), 400

    # 旧ハッシュ方式のユーザーはログイン成功時にArgon2へ自動移行する。
    if user.password_needs_rehash:
        user.set_password(form.password.data)
        db.session.commit()

    login_user(user)
    next_url = request.args.get("next")
    return redirect(next_url or url_for("qsos.list_qsos"))


@bp.get("/register")
def register():
    if not current_app.config.get("ALLOW_REGISTRATION", True):
        flash("Registration is disabled", "error")
        return redirect(url_for("auth.login"))
    if current_user.is_authenticated:
        return redirect(url_for("qsos.list_qsos"))
    form = RegisterForm()
    return render_template("auth/register.html", form=form)


@bp.post("/register")
def register_post():
    if not current_app.config.get("ALLOW_REGISTRATION", True):
        flash("Registration is disabled", "error")
        return redirect(url_for("auth.login"))
    if current_user.is_authenticated:
        return redirect(url_for("qsos.list_qsos"))

    form = RegisterForm()
    if not form.validate_on_submit():
        return render_template("auth/register.html", form=form), 400

    existing = User.query.filter_by(username=form.username.data).first()
    if existing:
        flash("Username already exists", "error")
        return render_template("auth/register.html", form=form), 400

    user = User(username=form.username.data)
    user.set_password(form.password.data)
    user.license_class = (form.license_class.data or "").strip() or None
    user.license_address = (form.license_address.data or "").strip() or None
    user.callsign = (form.callsign.data or "").strip().upper() or None
    if user.username == "admin":
        user.is_admin = True
    db.session.add(user)
    db.session.commit()

    login_user(user)
    return redirect(url_for("qsos.list_qsos"))


@bp.post("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("auth.login"))
