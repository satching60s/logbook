def test_register_login_and_create_qso(client):
    r = client.post(
        "/auth/register",
        data={"username": "alice", "password": "password123"},
        follow_redirects=True,
    )
    assert r.status_code == 200
    assert b"QSO" in r.data

    r = client.post(
        "/qsos/new",
        data={
            "CALL": "JA1AAA",
            "QSO_DATE": "2026-02-20",
            "TIME_ON": "12:34",
            "BAND": "20M",
            "FREQ": "14.074",
            "MODE": "FT8",
            "RST_SENT": "-10",
            "RST_RCVD": "-08",
            "NAME": "TARO",
            "QTH": "TOKYO",
            "COMMENT": "test",
        },
        follow_redirects=True,
    )
    assert r.status_code == 200
    assert b"JA1AAA" in r.data


def test_user_field_settings_can_require_fields(client):
    # ユーザー作成＆ログイン
    client.post(
        "/auth/register",
        data={"username": "carol", "password": "password123"},
        follow_redirects=True,
    )

    # QSO_DATEを必須に設定
    r = client.post(
        "/settings/fields",
        data={
            "operating_mode": "custom",
            "action": "save",
            "visible": ["CALL", "QSO_DATE"],
            "required": ["CALL", "QSO_DATE"],
        },
        follow_redirects=True,
    )
    assert r.status_code == 200

    # QSO_DATE無しで投稿するとバリデーションエラー（400）
    r = client.post(
        "/qsos/new",
        data={
            "CALL": "JA1ZZZ",
        },
        follow_redirects=True,
    )
    assert r.status_code == 400


def test_operating_mode_preset_contest_applies_fields(client):
    client.post(
        "/auth/register",
        data={"username": "dave", "password": "password123"},
        follow_redirects=True,
    )

    r = client.post(
        "/settings/fields",
        data={
            "operating_mode": "contest",
            "action": "apply_mode",
        },
        follow_redirects=True,
    )
    assert r.status_code == 200
    assert "コンテスト中心".encode("utf-8") in r.data

    r = client.get("/qsos/new")
    assert r.status_code == 200
    # コンテスト向けの代表項目ラベルがフォームに出ることを確認
    assert "コンテストID".encode("utf-8") in r.data
    assert "自局送信ナンバー".encode("utf-8") in r.data


def test_operating_mode_lotw_requires_basic_fields(client):
    client.post(
        "/auth/register",
        data={"username": "erin", "password": "password123"},
        follow_redirects=True,
    )

    client.post(
        "/settings/fields",
        data={
            "operating_mode": "lotw",
            "action": "apply_mode",
        },
        follow_redirects=True,
    )

    # LoTW重視プリセットでは CALL/QSO_DATE/BAND/MODE が必須
    r = client.post(
        "/qsos/new",
        data={
            "CALL": "JA1LOTW",
            "QSO_DATE": "2026-02-20",
            "MODE": "FT8",
        },
        follow_redirects=True,
    )
    assert r.status_code == 400


def test_login_invalid_password(client):
    client.post(
        "/auth/register",
        data={"username": "bob", "password": "password123"},
        follow_redirects=True,
    )
    client.post("/auth/logout", follow_redirects=True)

    r = client.post(
        "/auth/login",
        data={"username": "bob", "password": "wrong"},
        follow_redirects=True,
    )
    assert r.status_code == 400


def test_admin_page_forbidden_for_non_admin(client):
    client.post(
        "/auth/register",
        data={"username": "normal", "password": "password123"},
        follow_redirects=True,
    )
    r = client.get("/admin/users")
    assert r.status_code == 403


def test_admin_user_can_open_admin_page(client):
    client.post(
        "/auth/register",
        data={"username": "admin", "password": "admin123"},
        follow_redirects=True,
    )
    r = client.get("/admin/users")
    assert r.status_code == 200
    assert "管理: ユーザー一覧".encode("utf-8") in r.data


def test_password_is_stored_as_argon2_hash(client, app):
    client.post(
        "/auth/register",
        data={"username": "hashuser", "password": "password123"},
        follow_redirects=True,
    )

    from logbook.models import User

    with app.app_context():
        u = User.query.filter_by(username="hashuser").first()
        assert u is not None
        assert u.password_hash.startswith("$argon2id$")


def test_register_saves_license_and_callsign(client, app):
    client.post(
        "/auth/register",
        data={
            "username": "radio1",
            "password": "password123",
            "license_class": "2アマ",
            "license_address": "東京都千代田区",
            "callsign": "ja1xyz",
        },
        follow_redirects=True,
    )

    from logbook.models import User

    with app.app_context():
        u = User.query.filter_by(username="radio1").first()
        assert u is not None
        assert u.license_class == "2アマ"
        assert u.license_address == "東京都千代田区"
        assert u.callsign == "JA1XYZ"


def test_profile_can_add_and_delete_radios(client, app):
    client.post(
        "/auth/register",
        data={"username": "riguser", "password": "password123"},
        follow_redirects=True,
    )

    r = client.post(
        "/settings/radios",
        data={"rig_name": "IC-7300", "note": "常置場所"},
        follow_redirects=True,
    )
    assert r.status_code == 200
    assert "IC-7300".encode("utf-8") in r.data

    from logbook.models import UserRadio

    with app.app_context():
        radio = UserRadio.query.filter_by(rig_name="IC-7300").first()
        assert radio is not None
        radio_id = radio.id

    r = client.post(f"/settings/radios/{radio_id}/delete", follow_redirects=True)
    assert r.status_code == 200

    with app.app_context():
        radio = UserRadio.query.filter_by(id=radio_id).first()
        assert radio is None


def test_profile_updates_user_info(client, app):
    client.post(
        "/auth/register",
        data={"username": "profile1", "password": "password123"},
        follow_redirects=True,
    )

    r = client.post(
        "/settings/profile",
        data={
            "license_class": "1アマ",
            "license_address": "神奈川県横浜市",
            "callsign": "ja1abc",
        },
        follow_redirects=True,
    )
    assert r.status_code == 200

    from logbook.models import User

    with app.app_context():
        u = User.query.filter_by(username="profile1").first()
        assert u is not None
        assert u.license_class == "1アマ"
        assert u.license_address == "神奈川県横浜市"
        assert u.callsign == "JA1ABC"


def test_qso_form_shows_my_rig_dropdown_from_user_radios(client):
    client.post(
        "/auth/register",
        data={"username": "radioform", "password": "password123"},
        follow_redirects=True,
    )

    client.post(
        "/settings/radios",
        data={"rig_name": "FT-891", "note": "mobile"},
        follow_redirects=True,
    )

    client.post(
        "/settings/fields",
        data={
            "operating_mode": "custom",
            "action": "save",
            "visible": ["CALL", "MY_RIG"],
            "required": ["CALL"],
        },
        follow_redirects=True,
    )

    r = client.get("/qsos/new")
    assert r.status_code == 200
    assert "FT-891".encode("utf-8") in r.data


def test_qso_api_requires_api_key_and_returns_qsos(client):
    client.post(
        "/auth/register",
        data={"username": "apiuser", "password": "password123"},
        follow_redirects=True,
    )

    unauthorized = client.get("/api/v1/qsos")
    assert unauthorized.status_code == 401

    r = client.post("/settings/api-key/regenerate", follow_redirects=True)
    assert r.status_code == 200

    import re

    text = r.data.decode("utf-8")
    m = re.search(r'id="generated-api-key"[^>]*>([^<]+)<', text)
    assert m is not None
    api_key = m.group(1).strip()

    # QSOを1件作成
    client.post(
        "/qsos/new",
        data={
            "CALL": "JA1API",
            "QSO_DATE": "2026-02-20",
            "TIME_ON": "12:30",
            "BAND": "20M",
            "MODE": "FT8",
        },
        follow_redirects=True,
    )

    ok = client.get("/api/v1/qsos", headers={"X-API-Key": api_key})
    assert ok.status_code == 200
    data = ok.get_json()
    assert data is not None
    assert data["count"] >= 1
    assert any(q["call"] == "JA1API" for q in data["qsos"])


def test_dashboard_requires_login(client):
    r = client.get("/qsos/dashboard")
    assert r.status_code in (302, 401)


def test_dashboard_shows_daily_counts_for_last_30_days(client):
    from datetime import date

    today = date.today().isoformat()

    client.post(
        "/auth/register",
        data={"username": "dash1", "password": "password123"},
        follow_redirects=True,
    )

    client.post(
        "/qsos/new",
        data={
            "CALL": "JA1D01",
            "QSO_DATE": today,
            "TIME_ON": "12:00",
            "BAND": "20M",
            "MODE": "FT8",
        },
        follow_redirects=True,
    )
    client.post(
        "/qsos/new",
        data={
            "CALL": "JA1D02",
            "QSO_DATE": today,
            "TIME_ON": "12:30",
            "BAND": "20M",
            "MODE": "CW",
        },
        follow_redirects=True,
    )

    r = client.get("/qsos/dashboard")
    assert r.status_code == 200
    body = r.data.decode("utf-8")
    assert "ダッシュボード" in body
    assert 'id="daily-qso-chart"' in body
    assert today in body
    assert "合計 2 QSO" in body
