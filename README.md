# Web Logbook (Amateur Radio)

Flask製の軽量Webログブックです（マルチユーザ / QSO CRUD / ADIFインポート・エクスポート）。

## できること

- ユーザー登録・ログイン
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

データベースはデフォルトで Docker の名前付きボリューム（SQLite）に保存されます。

## QSO項目のカスタマイズ

ログイン後、ヘッダーの「設定」→「QSO項目」で以下ができます。

- 入力フォームに表示する項目のON/OFF
- 必須項目の指定（表示ONにも自動で入ります）
- **運用モード**: コンテスト中心 / 移動運用中心 / LoTW連携重視 をワンタッチ適用
- **カスタム項目**: カタログに無いADIFタグ（例: `MY_SOTA_REF`）を追加して入力フォームに表示

設計としては、よく使う項目はDBのカラムに、その他は `extra(JSON)` に保持します。
このため、ADIF取込で未知のタグがあっても「取りこぼさず保持→再出力」できます。

## スキーマ変更について（重要）

このMVPは Alembic 等のDBマイグレーションをまだ入れていません。
そのため、スキーマ変更（例: `QSO.extra` や `UserFieldSettings.operating_mode` 追加）を反映するにはDBを作り直す必要があります。

Dockerで動かしている場合は、ボリュームを削除して再起動してください。

```bash
docker compose down -v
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
