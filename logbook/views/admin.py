from __future__ import annotations

from functools import wraps

from flask import Blueprint, abort, flash, redirect, render_template, url_for
from flask_login import current_user, login_required

from ..extensions import db
from ..models import User


bp = Blueprint("admin", __name__, url_prefix="/admin")


def admin_required(func):
    """管理者ユーザーだけにアクセスを制限するデコレータ。"""

    @wraps(func)
    def _wrapped(*args, **kwargs):
        if not current_user.is_authenticated:
            return abort(401)
        if not getattr(current_user, "is_admin", False):
            return abort(403)
        return func(*args, **kwargs)

    return _wrapped


@bp.get("/users")
@login_required
@admin_required
def users():
    """ユーザー一覧（管理者向け）。"""

    rows = User.query.order_by(User.id.asc()).all()
    return render_template("admin/users.html", users=rows, title="管理: ユーザー一覧")


@bp.post("/users/<int:user_id>/toggle-admin")
@login_required
@admin_required
def toggle_admin(user_id: int):
    """対象ユーザーの管理者フラグを反転する。"""

    user = User.query.get_or_404(user_id)

    # 最後の管理者を誤って消すことを防ぐ
    if user.id == current_user.id and user.is_admin:
        admins = User.query.filter_by(is_admin=True).count()
        if admins <= 1:
            flash("最後の管理者は解除できません", "error")
            return redirect(url_for("admin.users"))

    user.is_admin = not bool(user.is_admin)
    db.session.commit()
    flash("管理者フラグを更新しました", "success")
    return redirect(url_for("admin.users"))
