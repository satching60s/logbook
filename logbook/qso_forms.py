from __future__ import annotations

"""QSO入力フォーム（動的生成）。

要件:
- ユーザーごとに「必要な項目だけ」表示したい
- さらに「必須項目」をユーザーごとに変えたい

実装:
- WTForms はフォームクラスを定義して使うのが基本だが、
  ここでは `type()` を使ってクラスを動的に生成する。
- フィールドキーはADIFタグ互換（大文字）を基本にする。
"""

import re
from typing import Any, Dict, Iterable, List, Tuple

from flask_wtf import FlaskForm
from wtforms import DateField, FloatField, IntegerField, SelectField, StringField, SubmitField, TextAreaField, TimeField
from wtforms.validators import DataRequired, Optional as OptionalValidator

from .qso_fields import QSOField, catalog_by_key


_SAFE_NAME_RE = re.compile(r"[^A-Z0-9_]")


def _safe_field_name(key: str) -> str:
    """WTFormsの属性名として安全な名前にする。

    多くのADIFタグは `A-Z0-9_` なのでそのまま使えるが、念のため正規化する。
    """

    k = key.upper()
    k = _SAFE_NAME_RE.sub("_", k)
    if not k or k[0].isdigit():
        k = f"F_{k}"
    return k


def build_qso_form(
    visible_keys: List[str],
    required_keys: List[str],
    *,
    initial: Dict[str, Any] | None = None,
    choice_overrides: Dict[str, List[tuple[str, str]]] | None = None,
) -> Tuple[FlaskForm, List[Tuple[str, QSOField, Any]]]:
    """ユーザー設定に応じたフォームを構築して返す。

    戻り値:
- `form`: FlaskFormインスタンス
- `render_fields`: テンプレートで順番通りに描画するための配列
  (key, field_def, form_field)
    """

    catalog = catalog_by_key()
    choices = {k.upper(): v for k, v in (choice_overrides or {}).items()}

    # 表示キーはユーザー設定を尊重する。
    # カタログに無いキーでも、カスタム項目として text フィールドで扱う。
    keys = [k.upper() for k in visible_keys if k]
    required = set(k.upper() for k in required_keys if k)

    attrs: Dict[str, Any] = {}
    render_fields: List[Tuple[str, QSOField, Any]] = []

    # 初期値は「キー→値」で渡される想定。
    # WTFormsの `data=` はフィールド名にマッチさせる必要があるので、
    # ここでは “safe化した名前” に合わせて辞書を作り直す。
    #
    # さらに、ADIF取り込み等で文字列として保存されている値を
    # DateField/TimeField/数値フィールド向けに型変換しておく。
    initial_typed: Dict[str, Any] = {}

    for key in keys:
        fdef = catalog.get(key) or QSOField(key=key, label_ja=f"カスタム: {key}")
        validators = [DataRequired()] if key in required else [OptionalValidator()]
        name = _safe_field_name(key)
        field = _make_field(fdef, validators, choices.get(key))
        attrs[name] = field

        if initial and key in initial:
            initial_typed[name] = _coerce_initial_value(fdef, initial[key])

    attrs["submit"] = SubmitField("Save")

    # 動的にFormクラスを生成
    DynamicQSOForm = type("DynamicQSOForm", (FlaskForm,), attrs)
    form = DynamicQSOForm(data=initial_typed)

    # テンプレ側で描画順を保つため、(key,def,field)の配列を作る
    for key in keys:
        fdef = catalog.get(key) or QSOField(key=key, label_ja=f"カスタム: {key}")
        name = _safe_field_name(key)
        render_fields.append((key, fdef, getattr(form, name)))

    return form, render_fields


def _coerce_initial_value(fdef: QSOField, value: Any) -> Any:
    """初期値の型をフィールド型に合わせる。

    例:
    - ADIF日付(YYYYMMDD)の文字列 → date
    - ADIF時刻(HHMMSS/HHmm)の文字列 → time
    """

    if value in (None, ""):
        return None

    # 既に期待型ならそのまま
    if fdef.field_type in ("text", "textarea"):
        return value

    try:
        if fdef.field_type == "float":
            return float(value)
        if fdef.field_type == "int":
            return int(value)
        if fdef.field_type == "date":
            from datetime import datetime

            if hasattr(value, "year"):
                return value
            s = str(value).strip()
            if len(s) == 8 and s.isdigit():
                return datetime.strptime(s, "%Y%m%d").date()
            return datetime.strptime(s, "%Y-%m-%d").date()
        if fdef.field_type == "time":
            from datetime import datetime

            if hasattr(value, "hour"):
                return value
            s = str(value).strip().replace(":", "")
            if len(s) >= 6:
                return datetime.strptime(s[:6], "%H%M%S").time()
            return datetime.strptime(s[:4], "%H%M").time()
    except Exception:
        # 型変換に失敗したら表示できないのでNoneに落とす
        return None

    return value


def _make_field(fdef: QSOField, validators, field_choices: List[tuple[str, str]] | None = None):
    """QSOField定義からWTFormsフィールドを生成。"""

    if fdef.field_type == "textarea":
        return TextAreaField(fdef.label_ja, validators=validators)
    if fdef.field_type == "date":
        return DateField(fdef.label_ja, validators=validators)
    if fdef.field_type == "time":
        return TimeField(fdef.label_ja, validators=validators)
    if fdef.field_type == "float":
        return FloatField(fdef.label_ja, validators=validators)
    if fdef.field_type == "int":
        return IntegerField(fdef.label_ja, validators=validators)
    if field_choices:
        return SelectField(fdef.label_ja, validators=validators, choices=field_choices)
    return StringField(fdef.label_ja, validators=validators)
