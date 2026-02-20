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
from ..models import UpdateLog, UserFieldSettings, UserRadio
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


@bp.get("/profile")
@login_required
def profile():
    """ユーザー基本情報と無線機一覧の設定画面。"""

    radios = UserRadio.query.filter_by(user_id=current_user.id).order_by(UserRadio.created_at.desc()).all()
    return render_template(
        "settings/profile.html",
        radios=radios,
        generated_api_key=None,
        title="設定: プロフィール",
    )


@bp.post("/profile")
@login_required
def profile_post():
    """ユーザーのプロフィール項目を保存する。"""

    license_class = (request.form.get("license_class") or "").strip()
    license_address = (request.form.get("license_address") or "").strip()
    callsign = (request.form.get("callsign") or "").strip().upper()

    if license_class and license_class not in {"1アマ", "2アマ", "3アマ", "4アマ"}:
        flash("免許種別が不正です", "error")
        return redirect(url_for("settings.profile"))

    current_user.license_class = license_class or None
    current_user.license_address = license_address or None
    current_user.callsign = callsign or None
    db.session.add(
        UpdateLog(
            user_id=current_user.id,
            event_type="PROFILE_UPDATED",
            resource_type="USER",
            resource_id=current_user.id,
            summary="プロフィールを更新",
            payload={
                "license_class": current_user.license_class,
                "callsign": current_user.callsign,
            },
        )
    )
    db.session.commit()
    flash("プロフィールを保存しました", "success")
    return redirect(url_for("settings.profile"))


@bp.post("/radios")
@login_required
def add_radio():
    """無線機をユーザーに追加する。"""

    rig_name = (request.form.get("rig_name") or "").strip()
    note = (request.form.get("note") or "").strip()

    if not rig_name:
        flash("無線機名は必須です", "error")
        return redirect(url_for("settings.profile"))

    radio = UserRadio(user_id=current_user.id, rig_name=rig_name[:120], note=note[:255] or None)
    db.session.add(radio)
    db.session.flush()
    db.session.add(
        UpdateLog(
            user_id=current_user.id,
            event_type="RADIO_ADDED",
            resource_type="RADIO",
            resource_id=radio.id,
            summary=f"無線機を追加: {radio.rig_name}",
            payload={"rig_name": radio.rig_name},
        )
    )
    db.session.commit()
    flash("無線機を追加しました", "success")
    return redirect(url_for("settings.profile"))


@bp.post("/radios/<int:radio_id>/delete")
@login_required
def delete_radio(radio_id: int):
    """ユーザー自身の無線機を削除する。"""

    radio = UserRadio.query.filter_by(id=radio_id, user_id=current_user.id).first_or_404()
    db.session.add(
        UpdateLog(
            user_id=current_user.id,
            event_type="RADIO_DELETED",
            resource_type="RADIO",
            resource_id=radio.id,
            summary=f"無線機を削除: {radio.rig_name}",
            payload={"rig_name": radio.rig_name},
        )
    )
    db.session.delete(radio)
    db.session.commit()
    flash("無線機を削除しました", "success")
    return redirect(url_for("settings.profile"))


@bp.post("/api-key/regenerate")
@login_required
def regenerate_api_key():
    """ユーザーAPIキーを再発行する。"""

    key = current_user.issue_api_key()
    db.session.add(
        UpdateLog(
            user_id=current_user.id,
            event_type="API_KEY_REGENERATED",
            resource_type="API_KEY",
            resource_id=current_user.id,
            summary="APIキーを再発行",
            payload={},
        )
    )
    db.session.commit()
    radios = UserRadio.query.filter_by(user_id=current_user.id).order_by(UserRadio.created_at.desc()).all()
    flash("APIキーを再発行しました（画面に表示される値を控えてください）", "success")
    return render_template(
        "settings/profile.html",
        radios=radios,
        generated_api_key=key,
        title="設定: プロフィール",
    )
