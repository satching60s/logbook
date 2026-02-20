from __future__ import annotations

"""設定画面（ユーザーごとの項目制御）。

要件:
- QSO項目を“考えられるものすべて”扱えるようにする（extra JSONで保持）
- そのうえで、入力フォームに出す項目をユーザーごとに制御したい
- さらに必須項目もユーザーごとに制御したい

このファイルでは「表示/必須のチェックボックス」を提供する。
"""

import re

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..extensions import db
from ..models import UserFieldSettings
from ..qso_fields import (
    CATALOG,
    MODE_PRESETS,
    default_required_fields,
    default_visible_fields,
    get_mode_preset,
    mode_choices,
    normalize_operating_mode,
)


bp = Blueprint("settings", __name__, url_prefix="/settings")


_KEY_RE = re.compile(r"^[A-Z0-9_]{1,40}$")


def _get_or_create_settings(user_id: int) -> UserFieldSettings:
    s = UserFieldSettings.query.filter_by(user_id=user_id).first()
    if s:
        return s
    mode = normalize_operating_mode("general")
    preset = get_mode_preset(mode)
    s = UserFieldSettings(
        user_id=user_id,
        visible_fields=list(preset.visible_fields) or default_visible_fields(),
        required_fields=list(preset.required_fields) or default_required_fields(),
        operating_mode=mode,
    )
    db.session.add(s)
    db.session.commit()
    return s


@bp.get("/fields")
@login_required
def fields():
    settings = _get_or_create_settings(current_user.id)
    visible = set(settings.visible_fields or [])
    required = set(settings.required_fields or [])

    catalog_keys = {f.key for f in CATALOG}
    custom_keys = sorted((visible | required) - catalog_keys)

    return render_template(
        "settings/fields.html",
        catalog=CATALOG,
        custom_keys=custom_keys,
        visible=visible,
        required=required,
        operating_mode=normalize_operating_mode(settings.operating_mode),
        mode_choices=mode_choices(),
        mode_presets=MODE_PRESETS,
        title="設定: QSO項目",
    )


@bp.post("/fields")
@login_required
def fields_post():
    settings = _get_or_create_settings(current_user.id)
    action = (request.form.get("action") or "save").strip().lower()
    operating_mode = normalize_operating_mode(request.form.get("operating_mode"))

    # HTMLのチェックボックスは同じnameで複数値を送る
    visible = request.form.getlist("visible")
    required = request.form.getlist("required")
    add_keys = request.form.get("add_keys") or ""

    # キーを正規化（大文字）
    visible = [v.strip().upper() for v in visible if v.strip()]
    required = [v.strip().upper() for v in required if v.strip()]

    # 追加カスタムタグ（カンマ/空白区切り）
    extras = []
    for part in re.split(r"[\s,]+", add_keys.strip().upper()):
        if part:
            extras.append(part)

    # 形式チェック（安全のため）
    visible = [k for k in visible if _KEY_RE.match(k)]
    required = [k for k in required if _KEY_RE.match(k)]
    extras = [k for k in extras if _KEY_RE.match(k)]

    # 「モードを適用」押下時は、選択中モードのプリセットをベースに再構成する。
    if action == "apply_mode":
        preset = get_mode_preset(operating_mode)
        visible_set = set(preset.visible_fields)
        required_set = set(preset.required_fields)
    else:
        # 必須は表示の部分集合に揃える（必須を選んだら自動で表示にも入れる）
        visible_set = set(visible)
        required_set = set(required)

    for r in required_set:
        visible_set.add(r)

    for k in extras:
        visible_set.add(k)

    # 表示順は「カタログ順 + カスタム順」に揃える
    catalog_keys = [f.key for f in CATALOG if f.key in visible_set]
    custom_keys = sorted(visible_set - set(catalog_keys))
    settings.visible_fields = catalog_keys + custom_keys

    required_set = required_set & visible_set
    settings.required_fields = [k for k in (catalog_keys + custom_keys) if k in required_set]
    settings.operating_mode = operating_mode

    db.session.commit()
    if action == "apply_mode":
        flash("運用モードのプリセットを適用しました", "success")
    else:
        flash("保存しました", "success")
    return redirect(url_for("settings.fields"))
