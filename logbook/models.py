from __future__ import annotations

"""DBモデル。

このアプリは「まず動く」を優先して Flask-SQLAlchemy の `db.create_all()` で
テーブル生成しています。

重要:
- スキーマ変更（カラム追加など）を本番運用で安全に行うには Alembic 等のマイグレーションが必要です。
- 現状は開発/個人利用のMVPとして、スキーマが変わったらDB（Dockerボリューム）を作り直す運用を想定します。
"""

from datetime import datetime
import hashlib
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db, login_manager


_ARGON2 = PasswordHasher()


class User(db.Model, UserMixin):
    """ログインユーザー。

    - `username` はログブック内の識別子（表示にも利用）
    - パスワードはハッシュ保存
    """

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    license_class = db.Column(db.String(16), nullable=True)
    license_address = db.Column(db.String(255), nullable=True)
    callsign = db.Column(db.String(32), nullable=True)
    is_admin = db.Column(db.Boolean, nullable=False, default=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    qsos = db.relationship("QSO", back_populates="user", cascade="all, delete-orphan")
    radios = db.relationship("UserRadio", back_populates="user", cascade="all, delete-orphan")
    api_key = db.relationship("UserApiKey", back_populates="user", uselist=False, cascade="all, delete-orphan")
    update_logs = db.relationship("UpdateLog", back_populates="user", cascade="all, delete-orphan")

    # ログイン時に旧ハッシュからArgon2へ移行すべきかを保持する一時フラグ
    _password_needs_rehash = False

    def set_password(self, password: str) -> None:
        # 新規保存は Argon2id を使う。
        self.password_hash = _ARGON2.hash(password)
        self._password_needs_rehash = False

    def check_password(self, password: str) -> bool:
        self._password_needs_rehash = False
        if not self.password_hash:
            return False

        # まず Argon2 として検証
        if self.password_hash.startswith("$argon2"):
            try:
                ok = _ARGON2.verify(self.password_hash, password)
                self._password_needs_rehash = _ARGON2.check_needs_rehash(self.password_hash)
                return bool(ok)
            except (VerifyMismatchError, InvalidHashError):
                return False

        # 旧方式(werkzeug)との互換。
        # 成功時は次回保存でArgon2へ上げるためフラグを立てる。
        ok = check_password_hash(self.password_hash, password)
        if ok:
            self._password_needs_rehash = True
        return ok

    @property
    def password_needs_rehash(self) -> bool:
        return bool(self._password_needs_rehash)

    def issue_api_key(self) -> str:
        """ユーザーAPIキーを再発行する（平文はこの戻り値でのみ取得可能）。"""

        plain = secrets.token_urlsafe(32)
        hashed = hashlib.sha256(plain.encode("utf-8")).hexdigest()
        if self.api_key is None:
            self.api_key = UserApiKey(user=self, key_hash=hashed)
            db.session.add(self.api_key)
        else:
            self.api_key.key_hash = hashed
            self.api_key.last_used_at = None
            db.session.add(self.api_key)
        return plain

    @staticmethod
    def find_by_api_key(plain_key: str):
        """平文APIキーからユーザーを特定する。"""

        if not plain_key:
            return None
        hashed = hashlib.sha256(plain_key.encode("utf-8")).hexdigest()
        api = UserApiKey.query.filter_by(key_hash=hashed).first()
        if api is None:
            return None
        api.last_used_at = datetime.now()
        db.session.commit()
        return api.user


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


class UserRadio(db.Model):
    """ユーザーが保有/利用する無線機（1ユーザー対多）。"""

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    rig_name = db.Column(db.String(120), nullable=False)
    note = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    user = db.relationship("User", back_populates="radios")


class UserApiKey(db.Model):
    """ユーザーごとのAPIキー（ハッシュのみ保持）。"""

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, unique=True, index=True)
    key_hash = db.Column(db.String(64), nullable=False, unique=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    last_used_at = db.Column(db.DateTime, nullable=True)

    user = db.relationship("User", back_populates="api_key")


class UpdateLog(db.Model):
    """ユーザーの更新履歴（REST APIで取得用）。"""

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    event_type = db.Column(db.String(40), nullable=False, index=True)
    resource_type = db.Column(db.String(40), nullable=False, index=True)
    resource_id = db.Column(db.Integer, nullable=True)
    summary = db.Column(db.String(255), nullable=True)
    payload = db.Column(db.JSON, nullable=False, default=dict)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now, index=True)

    user = db.relationship("User", back_populates="update_logs")

