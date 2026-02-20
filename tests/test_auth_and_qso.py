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
