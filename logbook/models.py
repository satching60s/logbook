from __future__ import annotations

"""DBモデル。

このアプリは「まず動く」を優先して Flask-SQLAlchemy の `db.create_all()` で
テーブル生成しています。

重要:
- スキーマ変更（カラム追加など）を本番運用で安全に行うには Alembic 等のマイグレーションが必要です。
- 現状は開発/個人利用のMVPとして、スキーマが変わったらDB（Dockerボリューム）を作り直す運用を想定します。
"""

from datetime import datetime

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db, login_manager


class User(db.Model, UserMixin):
    """ログインユーザー。

    - `username` はログブック内の識別子（表示にも利用）
    - パスワードはハッシュ保存
    """

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    qsos = db.relationship("QSO", back_populates="user", cascade="all, delete-orphan")

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)


@login_manager.user_loader
def load_user(user_id: str):
    return db.session.get(User, int(user_id))


class QSO(db.Model):
    """QSO（交信ログ）。

    ポリシー:
    - よく使う/検索に使う項目はカラムとして持つ（CALL/BAND/MODE等）
    - 「考えられるものすべて」の項目は `extra`(JSON) に保持して取りこぼしを防ぐ

    例: GRID, QSL, CONTEST番号, 衛星情報, 伝搬モードなどは `extra` 側で保持
    """

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)

    call = db.Column(db.String(32), nullable=False, index=True)
    qso_date = db.Column(db.Date, nullable=True, index=True)
    time_on = db.Column(db.Time, nullable=True)
    band = db.Column(db.String(16), nullable=True, index=True)
    freq_mhz = db.Column(db.Float, nullable=True)
    mode = db.Column(db.String(16), nullable=True, index=True)
    rst_sent = db.Column(db.String(8), nullable=True)
    rst_rcvd = db.Column(db.String(8), nullable=True)
    name = db.Column(db.String(64), nullable=True)
    qth = db.Column(db.String(64), nullable=True)
    comment = db.Column(db.Text, nullable=True)

    # ここが拡張フィールド。
    # - ADIFタグ（例: "GRIDSQUARE", "STATION_CALLSIGN"）をキーにして値を保存する
    # - SQLiteでもJSONとして扱えるが、内部的にはTEXT相当で保持されることが多い
    extra = db.Column(db.JSON, nullable=False, default=dict)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)

    user = db.relationship("User", back_populates="qsos")


class UserFieldSettings(db.Model):
    """ユーザーごとの「QSO項目の表示/必須」設定。

    要件:
    - ユーザーごとに「この項目は入力フォームに出す/出さない」を制御したい
    - さらに「必須項目」をユーザー単位で制御したい

    実装方針:
    - `visible_fields`: 画面に出すフィールドキーの配列
    - `required_fields`: 必須とするフィールドキーの配列（visibleの部分集合に揃える）
    """

    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), primary_key=True)
    visible_fields = db.Column(db.JSON, nullable=False, default=list)
    required_fields = db.Column(db.JSON, nullable=False, default=list)
    operating_mode = db.Column(db.String(20), nullable=False, default="general")

    user = db.relationship("User", backref=db.backref("field_settings", uselist=False))

