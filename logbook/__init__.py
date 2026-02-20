from __future__ import annotations

import os

from flask import Flask

from .extensions import csrf, db, login_manager
from .views.api import bp as api_bp
from .views.admin import bp as admin_bp
from .views.adif import bp as adif_bp
from .views.auth import bp as auth_bp
from .views.qsos import bp as qsos_bp
from .views.settings import bp as settings_bp


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__)

    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev")
    app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
        "DATABASE_URL", "sqlite:///./logbook.db"
    )
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["ALLOW_REGISTRATION"] = os.environ.get("ALLOW_REGISTRATION", "1") == "1"
    app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024  # 10MB

    if test_config:
        app.config.update(test_config)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    app.register_blueprint(auth_bp)
    app.register_blueprint(qsos_bp)
    app.register_blueprint(adif_bp)
    app.register_blueprint(settings_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(api_bp)

    from .models import UpdateLog, User, UserApiKey, UserRadio  # noqa: F401

    with app.app_context():
        db.create_all()
        _ensure_runtime_schema()
        _bootstrap_admin_user()

    @app.get("/")
    def index():
        from flask import redirect, url_for

        return redirect(url_for("qsos.list_qsos"))

    return app


def _ensure_runtime_schema() -> None:
    """SQLite向けの最小スキーマ補正。

    目的:
    - `db.create_all()` は既存テーブルに列追加しないため、
      旧DBをそのまま使うと 500 になることがある。
    - MVP運用として、必要最小限の `ALTER TABLE` だけ自動で補正する。
    """

    engine = db.engine
    if engine.dialect.name != "sqlite":
        return

    with engine.begin() as conn:
        user_cols = [r[1] for r in conn.exec_driver_sql('PRAGMA table_info("user")').fetchall()]
        if "is_admin" not in user_cols:
            conn.exec_driver_sql('ALTER TABLE "user" ADD COLUMN is_admin BOOLEAN NOT NULL DEFAULT 0')
        if "license_class" not in user_cols:
            conn.exec_driver_sql('ALTER TABLE "user" ADD COLUMN license_class TEXT')
        if "license_address" not in user_cols:
            conn.exec_driver_sql('ALTER TABLE "user" ADD COLUMN license_address TEXT')
        if "callsign" not in user_cols:
            conn.exec_driver_sql('ALTER TABLE "user" ADD COLUMN callsign TEXT')

        qso_cols = [r[1] for r in conn.exec_driver_sql('PRAGMA table_info("qso")').fetchall()]
        if "extra" not in qso_cols:
            conn.exec_driver_sql("ALTER TABLE qso ADD COLUMN extra TEXT NOT NULL DEFAULT '{}' ")

        ufs_cols = [r[1] for r in conn.exec_driver_sql('PRAGMA table_info("user_field_settings")').fetchall()]
        if "operating_mode" not in ufs_cols:
            conn.exec_driver_sql("ALTER TABLE user_field_settings ADD COLUMN operating_mode TEXT NOT NULL DEFAULT 'general'")


def _bootstrap_admin_user() -> None:
    """`admin` ユーザーが存在する場合は管理者権限を付与する。"""

    from .models import User

    admin = User.query.filter_by(username="admin").first()
    if admin and not admin.is_admin:
        admin.is_admin = True
        db.session.commit()
