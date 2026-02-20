from __future__ import annotations

from datetime import date, timedelta

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import func

from ..extensions import db
from ..models import QSO, UpdateLog, UserFieldSettings, UserRadio
from ..qso_fields import (
    catalog_by_key,
    default_required_fields,
    default_visible_fields,
    get_mode_preset,
    normalize_operating_mode,
)
from ..qso_forms import build_qso_form


def _safe_field_name(key: str) -> str:
    """動的フォーム側と同等の“安全なフィールド名”を返す。

    実装意図:
    - WTFormsの属性名はPython識別子の制約がある
    - そのため、ADIFタグをそのまま使えない場合に備えて正規化する

    ここは `logbook/qso_forms.py` と同じルールに揃える。
    """

    import re

    k = (key or "").upper()
    k = re.sub(r"[^A-Z0-9_]", "_", k)
    if not k or k[0].isdigit():
        k = f"F_{k}"
    return k


bp = Blueprint("qsos", __name__, url_prefix="/qsos")


# --------
# ここから下は「動的フォーム」対応。
#
# ユーザーごとに入力項目の要否を制御するため、
# QSO入力フォームは固定のWTFormsではなく、設定に合わせて生成する。
# --------


def _get_or_create_settings(user_id: int) -> UserFieldSettings:
    """ユーザーのフィールド設定を取得（なければ初期値で作成）する。"""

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


def _radio_choice_overrides(user_id: int) -> dict[str, list[tuple[str, str]]]:
    """ユーザー登録済み無線機を `MY_RIG` の選択肢として返す。"""

    radios = UserRadio.query.filter_by(user_id=user_id).order_by(UserRadio.created_at.desc()).all()
    if not radios:
        return {}
    choices = [("", "未選択")] + [(r.rig_name, r.rig_name) for r in radios]
    return {"MY_RIG": choices}


def _append_update_log(user_id: int, event_type: str, resource_type: str, resource_id: int | None, summary: str, payload: dict | None = None) -> None:
    db.session.add(
        UpdateLog(
            user_id=user_id,
            event_type=event_type,
            resource_type=resource_type,
            resource_id=resource_id,
            summary=summary,
            payload=payload or {},
        )
    )


def _qso_to_initial(qso: QSO) -> dict:
    """DBのQSO→フォーム初期値。

    - 主要カラムは対応するADIF互換キーへ
    - `extra` は上書きで取り込む（カラムよりextraを優先しないよう注意）
    """

    initial = {
        "CALL": qso.call,
        "QSO_DATE": qso.qso_date,
        "TIME_ON": qso.time_on,
        "BAND": qso.band,
        "FREQ": qso.freq_mhz,
        "MODE": qso.mode,
        "RST_SENT": qso.rst_sent,
        "RST_RCVD": qso.rst_rcvd,
        "NAME": qso.name,
        "QTH": qso.qth,
        "COMMENT": qso.comment,
    }
    if isinstance(qso.extra, dict):
        # extraの方が“全項目”を保持しているため、初期値としても活用する。
        # ただし、フォーム側で型変換（date/time/数値）を行うので、
        # ここでは基本的に文字列のまま渡してよい。
        for k, v in qso.extra.items():
            if k not in initial:
                initial[k] = v
    return initial


def _apply_form_to_qso(qso: QSO, form, visible_keys: list[str]) -> None:
    """フォーム入力→QSOへ反映。

    - 主要カラムに落とせるものはカラムに保存
    - それ以外は `extra` に保存

    ポイント:
    - 画面で非表示の項目は値を触らない（ユーザーが“隠しただけ”の可能性があるため）
    """

    if qso.extra is None or not isinstance(qso.extra, dict):
        qso.extra = {}

    # カラムに保存する“代表項目”
    mapping = {
        "CALL": "call",
        "QSO_DATE": "qso_date",
        "TIME_ON": "time_on",
        "BAND": "band",
        "FREQ": "freq_mhz",
        "MODE": "mode",
        "RST_SENT": "rst_sent",
        "RST_RCVD": "rst_rcvd",
        "NAME": "name",
        "QTH": "qth",
        "COMMENT": "comment",
    }

    catalog = catalog_by_key()

    for key in visible_keys:
        # WTFormsの属性名は安全化済み（qso_forms側と揃える）
        safe_name = _safe_field_name(key)
        field = getattr(form, safe_name, None)
        if field is None:
            # 万一、キーが変換されるケースではextra保存を諦める
            continue
        value = field.data

        if key in mapping:
            setattr(qso, mapping[key], value if value not in ("", None) else None)
        else:
            # extraは「JSONで確実に保存できる」よう文字列に寄せる。
            # さらにADIFとの相性を良くするため、日付/時刻はADIF形式に正規化する。
            if value in ("", None):
                qso.extra.pop(key, None)
            else:
                qso.extra[key] = _to_adif_string(value, catalog.get(key))


def _to_adif_string(value, fdef):
    """extra格納用に値をADIF寄りの文字列へ変換する。"""

    if value is None:
        return None

    try:
        if fdef and fdef.field_type == "date":
            return value.strftime("%Y%m%d")
        if fdef and fdef.field_type == "time":
            return value.strftime("%H%M%S")
        if fdef and fdef.field_type in ("float", "int"):
            return str(value)
    except Exception:
        return str(value)

    return str(value)


@bp.get("/")
@login_required
def list_qsos():
    call = (request.args.get("call") or "").strip().upper()
    band = (request.args.get("band") or "").strip().upper()
    mode = (request.args.get("mode") or "").strip().upper()

    query = QSO.query.filter_by(user_id=current_user.id)
    if call:
        query = query.filter(QSO.call.ilike(f"%{call}%"))
    if band:
        query = query.filter(QSO.band.ilike(f"%{band}%"))
    if mode:
        query = query.filter(QSO.mode.ilike(f"%{mode}%"))

    qsos = query.order_by(QSO.qso_date.desc().nullslast(), QSO.created_at.desc()).all()
    return render_template(
        "qsos/list.html",
        qsos=qsos,
        filters={"call": call, "band": band, "mode": mode},
    )


@bp.get("/dashboard")
@login_required
def dashboard():
    days = 30
    end_date = date.today()
    start_date = end_date - timedelta(days=days - 1)

    rows = (
        QSO.query.with_entities(QSO.qso_date, func.count(QSO.id))
        .filter(
            QSO.user_id == current_user.id,
            QSO.qso_date.isnot(None),
            QSO.qso_date >= start_date,
            QSO.qso_date <= end_date,
        )
        .group_by(QSO.qso_date)
        .order_by(QSO.qso_date.asc())
        .all()
    )
    counts = {d: c for d, c in rows if d is not None}

    labels = []
    values = []
    total_qsos = 0
    max_count = 0
    current = start_date
    while current <= end_date:
        count = int(counts.get(current, 0))
        labels.append(current.isoformat())
        values.append(count)
        total_qsos += count
        if count > max_count:
            max_count = count
        current += timedelta(days=1)

    return render_template(
        "qsos/dashboard.html",
        labels=labels,
        values=values,
        start_date=start_date,
        end_date=end_date,
        total_qsos=total_qsos,
        max_count=max_count,
        days=days,
    )


@bp.get("/new")
@login_required
def new_qso():
    settings = _get_or_create_settings(current_user.id)
    form, render_fields = build_qso_form(
        settings.visible_fields,
        settings.required_fields,
        initial={},
        choice_overrides=_radio_choice_overrides(current_user.id),
    )
    return render_template(
        "qsos/form.html",
        form=form,
        render_fields=render_fields,
        title="New QSO",
    )


@bp.post("/new")
@login_required
def new_qso_post():
    settings = _get_or_create_settings(current_user.id)
    form, render_fields = build_qso_form(
        settings.visible_fields,
        settings.required_fields,
        initial={},
        choice_overrides=_radio_choice_overrides(current_user.id),
    )

    if not form.validate_on_submit():
        return (
            render_template(
                "qsos/form.html",
                form=form,
                render_fields=render_fields,
                title="New QSO",
            ),
            400,
        )

    qso = QSO(user_id=current_user.id)
    _apply_form_to_qso(qso, form, settings.visible_fields)
    # CALLは検索で重要なので大文字に寄せる
    if qso.call:
        qso.call = qso.call.strip().upper()
    db.session.add(qso)
    db.session.flush()
    _append_update_log(
        user_id=current_user.id,
        event_type="QSO_CREATED",
        resource_type="QSO",
        resource_id=qso.id,
        summary=f"QSOを追加: {qso.call}",
        payload={"call": qso.call, "band": qso.band, "mode": qso.mode},
    )
    db.session.commit()
    flash("Saved", "success")
    return redirect(url_for("qsos.list_qsos"))


@bp.get("/<int:qso_id>/edit")
@login_required
def edit_qso(qso_id: int):
    qso = QSO.query.filter_by(id=qso_id, user_id=current_user.id).first_or_404()
    settings = _get_or_create_settings(current_user.id)
    initial = _qso_to_initial(qso)
    form, render_fields = build_qso_form(
        settings.visible_fields,
        settings.required_fields,
        initial=initial,
        choice_overrides=_radio_choice_overrides(current_user.id),
    )
    return render_template(
        "qsos/form.html",
        form=form,
        render_fields=render_fields,
        title="Edit QSO",
    )


@bp.post("/<int:qso_id>/edit")
@login_required
def edit_qso_post(qso_id: int):
    qso = QSO.query.filter_by(id=qso_id, user_id=current_user.id).first_or_404()
    settings = _get_or_create_settings(current_user.id)
    initial = _qso_to_initial(qso)
    form, render_fields = build_qso_form(
        settings.visible_fields,
        settings.required_fields,
        initial=initial,
        choice_overrides=_radio_choice_overrides(current_user.id),
    )
    if not form.validate_on_submit():
        return (
            render_template(
                "qsos/form.html",
                form=form,
                render_fields=render_fields,
                title="Edit QSO",
            ),
            400,
        )

    _apply_form_to_qso(qso, form, settings.visible_fields)
    if qso.call:
        qso.call = qso.call.strip().upper()

    _append_update_log(
        user_id=current_user.id,
        event_type="QSO_UPDATED",
        resource_type="QSO",
        resource_id=qso.id,
        summary=f"QSOを更新: {qso.call}",
        payload={"call": qso.call, "band": qso.band, "mode": qso.mode},
    )
    db.session.commit()
    flash("Updated", "success")
    return redirect(url_for("qsos.list_qsos"))


@bp.post("/<int:qso_id>/delete")
@login_required
def delete_qso(qso_id: int):
    qso = QSO.query.filter_by(id=qso_id, user_id=current_user.id).first_or_404()
    call = qso.call
    _append_update_log(
        user_id=current_user.id,
        event_type="QSO_DELETED",
        resource_type="QSO",
        resource_id=qso.id,
        summary=f"QSOを削除: {call}",
        payload={"call": call},
    )
    db.session.delete(qso)
    db.session.commit()
    flash("Deleted", "success")
    return redirect(url_for("qsos.list_qsos"))

