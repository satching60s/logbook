# Web Logbook (Amateur Radio)

Flask製の軽量Webログブックです（マルチユーザ / QSO CRUD / ADIFインポート・エクスポート）。

## できること

- ユーザー登録・ログイン
- パスワードは Argon2id でハッシュ保存（旧方式ハッシュはログイン時に自動移行）
- ユーザープロフィールに「免許種別 / 免許状住所 / コールサイン」を保持
- ユーザーごとに無線機を複数登録（1:N）
- タブレット/スマホ向けレスポンシブ対応
- ダッシュボード（日次交信件数グラフ、直近30日）
- QSO取得REST API（ユーザーごとAPIキー認証）
- 管理者ロール（`is_admin`）と管理画面（ユーザー一覧/管理者切替）
- QSOの追加/編集/削除/一覧（ユーザーごと）
- 設定画面で「表示するQSO項目/必須項目」をユーザーごとに制御
- 設定画面で「運用モード（標準/コンテスト/移動運用/LoTW重視/カスタム）」をユーザーごとに切替
- カタログ外のADIFタグもカスタム項目として追加可能
- ADIF `.adi` のインポート（ユーザーのQSOとして登録）
- ADIF エクスポート（自分のQSOを出力）

## ローカル実行（Docker）

```bash
docker compose up --build
```

起動後: `http://localhost:8000`

データベースはデフォルトでローカルの `./data` ディレクトリ（SQLite）に保存されます。

## QSO項目のカスタマイズ

ログイン後、ヘッダーの「設定」→「QSO項目」で以下ができます。

- 入力フォームに表示する項目のON/OFF
- 必須項目の指定（表示ONにも自動で入ります）
- **運用モード**: コンテスト中心 / 移動運用中心 / LoTW連携重視 をワンタッチ適用
- **カスタム項目**: カタログに無いADIFタグ（例: `MY_SOTA_REF`）を追加して入力フォームに表示

設計としては、よく使う項目はDBのカラムに、その他は `extra(JSON)` に保持します。
このため、ADIF取込で未知のタグがあっても「取りこぼさず保持→再出力」できます。

## 管理者機能

- ユーザー名が `admin` のアカウントは管理者として扱われます。
- 管理者でログインするとヘッダーに「管理」メニューが表示されます。
- 管理画面ではユーザー一覧の参照と管理者フラグの切替ができます。

## ユーザー情報の追加項目

- 免許種別（1アマ〜4アマ）
- 免許状の住所
- コールサイン

これらは登録時に入力でき、管理画面のユーザー一覧でも確認できます。

## 無線機の登録（複数）

- 「プロフィール」画面から、ユーザーごとに無線機を複数登録できます。
- 無線機名（必須）とメモを保存できます。
- 登録した無線機はQSO入力の `MY_RIG` 項目でプルダウン選択できます。

## QSO取得 REST API

- プロフィール画面でAPIキーを再発行できます（再発行時に旧キーは無効）。
- ヘッダー `X-API-Key` で認証して、自分のQSO一覧を取得できます。

例:

```bash
curl -H "X-API-Key: YOUR_API_KEY" "http://localhost:8000/api/v1/qsos?limit=50"
```

## スキーマ変更について（重要）

このMVPは Alembic 等のDBマイグレーションをまだ入れていません。
そのため、スキーマ変更（例: `QSO.extra` や `UserFieldSettings.operating_mode` 追加）を反映するにはDBを作り直す必要があります。

Dockerで動かしている場合は、`./data` を削除して再起動してください。

```bash
docker compose down
rm -rf ./data
docker compose up -d --build
```

## ローカル実行（Python）

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export SECRET_KEY=dev
export DATABASE_URL=sqlite:///./logbook.db
flask --app wsgi run --host 0.0.0.0 --port 8000
```

## 環境変数

- `SECRET_KEY` : セッション署名キー（本番は必須）
- `DATABASE_URL` : SQLAlchemy接続文字列（例 `sqlite:////data/logbook.db`）
- `ALLOW_REGISTRATION` : `1` の場合に新規登録を許可（デフォルト `1`）

## テスト

```bash
pip install -r requirements-dev.txt
pytest
```

## CI（GitHub Actions）

- `lint` ジョブ: `ruff check .`
- `pytest` ジョブ: テスト実行
- `docker-build` ジョブ: Dockerイメージのビルド検証
