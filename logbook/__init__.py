from __future__ import annotations

import os

from flask import Flask

from .extensions import csrf, db, login_manager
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

    from .models import User  # noqa: F401

    with app.app_context():
        db.create_all()

    @app.get("/")
    def index():
        from flask import redirect, url_for

        return redirect(url_for("qsos.list_qsos"))

    return app
