from __future__ import annotations

from functools import wraps

from flask import Blueprint, jsonify, request

from ..models import QSO, User


bp = Blueprint("api", __name__, url_prefix="/api/v1")


def _extract_api_key() -> str:
    """ヘッダー優先でAPIキーを取り出す。"""

    return (
        request.headers.get("X-API-Key")
        or request.headers.get("Authorization", "").removeprefix("Bearer ").strip()
        or request.args.get("api_key", "")
    ).strip()


def api_key_required(func):
    @wraps(func)
    def _wrapped(*args, **kwargs):
        key = _extract_api_key()
        user = User.find_by_api_key(key)
        if user is None:
            return jsonify({"error": "invalid_api_key"}), 401
        return func(user, *args, **kwargs)

    return _wrapped


def _list_qsos_response(user: User):
    """ユーザー自身のQSO一覧を新しい順で返す。"""

    try:
        limit = int(request.args.get("limit", "100"))
    except ValueError:
        limit = 100
    limit = max(1, min(limit, 500))

    qsos = (
        QSO.query.filter_by(user_id=user.id)
        .order_by(QSO.qso_date.desc().nullslast(), QSO.created_at.desc())
        .limit(limit)
        .all()
    )

    return jsonify(
        {
            "user": {
                "id": user.id,
                "username": user.username,
                "callsign": user.callsign,
            },
            "count": len(qsos),
            "qsos": [
                {
                    "id": q.id,
                    "call": q.call,
                    "qso_date": q.qso_date.isoformat() if q.qso_date else None,
                    "time_on": q.time_on.isoformat() if q.time_on else None,
                    "band": q.band,
                    "freq_mhz": q.freq_mhz,
                    "mode": q.mode,
                    "rst_sent": q.rst_sent,
                    "rst_rcvd": q.rst_rcvd,
                    "name": q.name,
                    "qth": q.qth,
                    "comment": q.comment,
                    "extra": q.extra or {},
                    "created_at": q.created_at.isoformat(),
                    "updated_at": q.updated_at.isoformat(),
                }
                for q in qsos
            ],
        }
    )


@bp.get("/qsos")
@api_key_required
def list_qsos_api(user: User):
    return _list_qsos_response(user)
