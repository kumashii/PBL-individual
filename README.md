# 英語字幕学習アプリ

Next.js、FastAPI、PostgreSQL を Docker Compose で起動する開発環境です。

## 必要なもの

- Docker
- Docker Compose v2（`docker compose` コマンド）

## 起動

リポジトリのルートで実行します。

```bash
cp .env.example .env
docker compose up --build
```

初回はイメージのビルドと PostgreSQL の初期化があるため、起動まで少し時間がかかります。バックエンドはデータベースのヘルスチェックが成功してから起動し、フロントエンドはそのあと、`GET /api/health` が成功してから起動します。

| サービス | URL | 説明 |
|----------|-----|------|
| frontend | http://localhost:3000 | トップページ（Next.js） |
| backend | http://localhost:8000/api/health | ヘルスチェック（FastAPI） |
| db | localhost:5432 | PostgreSQL |

`.env` を置かない場合、`docker-compose.yml` は `.env.example` と同じローカル用のダミー値を使います。`POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` を変えるときは、`DATABASE_URL` も同じ値に合わせてください。`.env` はリポジトリに含めません。

## 動作確認

トップページ:

```bash
curl -fsS http://localhost:3000
```

データベースに接続できるとき、ヘルスチェックは HTTP 200 で次を返します。

```bash
curl -fsS http://localhost:8000/api/health
```

```json
{"status":"ok","db":"ok"}
```

データベースを止めると、プロセスは応答したまま HTTP 503 と `{"status":"error","db":"error"}` を返します。

```bash
docker compose stop db
curl -i http://localhost:8000/api/health
docker compose start db
```

## 停止

```bash
docker compose down
```

データベースのデータは `postgres_data` ボリュームに残ります。データとフロントエンドの依存関係ボリュームも消す場合は `docker compose down -v` を使います。

## 開発

`frontend/` と `backend/` はコンテナにマウントしているため、ソースの変更は再ビルドなしで反映されます。フロントエンドは Next.js の開発サーバ、バックエンドは Uvicorn の `--reload` です。

`frontend/package.json` または `backend/requirements.txt` を変えたときは、イメージを作り直します。

```bash
docker compose up --build
```

フロントエンドの `node_modules` は名前付きボリューム `frontend_node_modules` に置いています。依存関係が古いときは `docker compose down -v` のあと、もう一度 `docker compose up --build` してください。

## この段階で入れていないもの

- データベースのマイグレーション（Alembic を含む）。スキーマ作成は別作業です。
- 字幕取得、単語帳などの機能。
