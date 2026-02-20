from __future__ import annotations

from io import BytesIO

from flask import Blueprint, flash, redirect, render_template, send_file, url_for
from flask_login import current_user, login_required

from ..adif import export_adif, parse_adif
from ..importers import get_importer
from ..extensions import db
from ..forms import ADIFImportForm
from ..models import QSO


bp = Blueprint("adif", __name__, url_prefix="/adif")


# ADIFの取り込みは「メジャーどころの方言」を吸収しつつ、
# 最終的には全タグを `QSO.extra(JSON)` に保持して取りこぼしを避ける。
#
# 取り込み元の選択（Auto/WSJT-X/JTDX/HAMLOG…）はImporterパターンで実現している。


@bp.get("/import")
@login_required
def import_adif():
    form = ADIFImportForm()
    return render_template("adif/import.html", form=form)


@bp.post("/import")
@login_required
def import_adif_post():
    form = ADIFImportForm()
    if not form.validate_on_submit():
        return render_template("adif/import.html", form=form), 400

    f = form.file.data
    raw = f.read() or b""
    importer = get_importer(form.source.data or "auto", raw)
    records = parse_adif(raw, encoding=importer.preferred_encoding)
    created = 0
    for rec in records:
        n = importer.normalize(rec)
        if n is None:
            continue

        qso = QSO(
            user_id=current_user.id,
            call=n.call,
            qso_date=n.qso_date,
            time_on=n.time_on,
            band=n.band,
            freq_mhz=n.freq_mhz,
            mode=n.mode,
            rst_sent=n.rst_sent,
            rst_rcvd=n.rst_rcvd,
            name=n.name,
            qth=n.qth,
            comment=n.comment,
            extra=n.extra or {},
        )
        db.session.add(qso)
        created += 1

    db.session.commit()
    flash(f"Imported {created} QSOs ({importer.label})", "success")
    return redirect(url_for("qsos.list_qsos"))


@bp.get("/export")
@login_required
def export_my_adif():
    qsos = (
        QSO.query.filter_by(user_id=current_user.id)
        .order_by(QSO.qso_date.asc().nullslast(), QSO.created_at.asc())
        .all()
    )

    payload = []
    for qso in qsos:
        record = {}
        # 主要カラム→ADIF互換キー
        record["CALL"] = qso.call
        record["QSO_DATE"] = qso.qso_date.strftime("%Y%m%d") if qso.qso_date else None
        record["TIME_ON"] = qso.time_on.strftime("%H%M%S") if qso.time_on else None
        record["BAND"] = qso.band
        record["FREQ"] = f"{qso.freq_mhz:.6f}" if qso.freq_mhz is not None else None
        record["MODE"] = qso.mode
        record["RST_SENT"] = qso.rst_sent
        record["RST_RCVD"] = qso.rst_rcvd
        record["NAME"] = qso.name
        record["QTH"] = qso.qth
        record["COMMENT"] = qso.comment

        # extraに保存した“全部”を足す（カラムより優先しない）
        if isinstance(qso.extra, dict):
            for k, v in qso.extra.items():
                if k not in record:
                    record[k] = v

        payload.append(record)

    content = export_adif(payload)
    bio = BytesIO(content.encode("utf-8"))
    return send_file(
        bio,
        mimetype="text/plain; charset=utf-8",
        as_attachment=True,
        download_name="logbook.adi",
    )

