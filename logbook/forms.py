from __future__ import annotations

from datetime import datetime
from typing import Optional

from flask_wtf import FlaskForm
from wtforms import (
    DateField,
    FileField,
    FloatField,
    PasswordField,
    SelectField,
    StringField,
    SubmitField,
    TextAreaField,
    TimeField,
)
from wtforms.validators import DataRequired, Length, Optional as OptionalValidator


class RegisterForm(FlaskForm):
    username = StringField("Username", validators=[DataRequired(), Length(min=3, max=80)])
    password = PasswordField("Password", validators=[DataRequired(), Length(min=6, max=128)])
    license_class = SelectField(
        "免許種別",
        choices=[
            ("", "未設定"),
            ("1アマ", "1アマ"),
            ("2アマ", "2アマ"),
            ("3アマ", "3アマ"),
            ("4アマ", "4アマ"),
        ],
        default="",
        validators=[OptionalValidator()],
    )
    license_address = StringField("免許状の住所", validators=[OptionalValidator(), Length(max=255)])
    callsign = StringField("コールサイン", validators=[OptionalValidator(), Length(max=32)])
    submit = SubmitField("Register")


class LoginForm(FlaskForm):
    username = StringField("Username", validators=[DataRequired()])
    password = PasswordField("Password", validators=[DataRequired()])
    submit = SubmitField("Login")


# QSO入力フォームは固定定義ではなく「ユーザー設定に応じて動的生成」する。
# 実体は `logbook/qso_forms.py` を参照。


class ADIFImportForm(FlaskForm):
    source = SelectField(
        "Source",
        choices=[
            ("auto", "Auto"),
            ("generic", "Generic ADIF"),
            ("wsjtx", "WSJT-X"),
            ("jtdx", "JTDX"),
            ("hamlog", "HAMLOG"),
            ("loghx", "LogHX"),
        ],
        default="auto",
    )
    file = FileField("ADIF (.adi)", validators=[DataRequired()])
    submit = SubmitField("Import")


def parse_adif_date(value: Optional[str]):
    """ADIFの `YYYYMMDD` 形式を date に変換する（失敗時はNone）。"""
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y%m%d").date()
    except ValueError:
        return None


def parse_adif_time(value: Optional[str]):
    """ADIFの `HHMMSS` / `HHMM` 形式を time に変換する（失敗時はNone）。"""
    if not value:
        return None
    for fmt in ("%H%M%S", "%H%M"):
        try:
            return datetime.strptime(value, fmt).time()
        except ValueError:
            continue
    return None
