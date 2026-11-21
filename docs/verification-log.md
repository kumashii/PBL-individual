# 検証ログ

## 2026-11-21 環境構築（issue #1）

### 確認内容

- `docker compose up --build -d` で frontend、backend、db の3コンテナが起動する
- http://localhost:3000 にトップページが表示される
- http://localhost:8000/api/health が、DB に接続できるとき `{"status":"ok","db":"ok"}` を返す
- DB を止めたとき、同じ API が失敗ステータスを返す

### 結果

成功。

| 確認 | 結果 |
|------|------|
| `docker compose ps` | frontend / backend / db が起動。db は healthy |
| `GET /api/health`（db 起動中） | HTTP 200、`{"status":"ok","db":"ok"}` |
| `docker compose stop db` のあと `GET /api/health` | HTTP 503、`{"status":"error","db":"error"}`。frontend は HTTP 200 のまま |
| `docker compose start db` のあと `GET /api/health` | HTTP 200、`{"status":"ok","db":"ok"}` に戻る |
| http://localhost:3000 | HTTP 200。ヘッドレス Chrome で「英語字幕学習アプリ」と「開発環境が起動しています。」を表示 |

### 既知の問題

- この検証用 VM では、iptables-legacy の FORWARD が DROP のまま、Compose ネットワークの許可が nftables 側だけに入っていた。コンテナ間の TCP がタイムアウトし、最初のヘルスチェックは 503 だった。ホストで `iptables-legacy -P FORWARD ACCEPT` にしたあと、DB 接続は成功した。通常の Docker ホストではこの操作は不要で、アプリケーションの不具合ではない。
- Alembic などのマイグレーションは入れていない（issue #2）。
- 字幕取得、単語帳などの機能はまだない。トップページは起動確認用の表示だけである。

## 2026-11-21 レビュー反映（issue #1、`feature/setup-docker-compose`）

`dev` から切った `feature/setup-docker-compose` で、起動順と `.dockerignore` を直したあとに再確認した。

### 確認内容

- `docker compose up --build -d --force-recreate` で3サービスが起動する
- db が healthy になったあと backend が起動し、`GET /api/health` が成功してから frontend が起動する
- DB 停止時と再開時のヘルスチェック
- http://localhost:3000 のトップページ

### 結果

成功。

| 確認 | 結果 |
|------|------|
| 起動順 | db が healthy → backend が healthy → frontend が起動 |
| db / backend の healthcheck | どちらも `start_period=10s`。backend は `GET /api/health` |
| `GET /api/health`（db 起動中） | HTTP 200、`{"status":"ok","db":"ok"}` |
| `docker compose stop db` のあと | HTTP 503、`{"status":"error","db":"error"}`。frontend は HTTP 200 |
| `docker compose start db` のあと | HTTP 200、`{"status":"ok","db":"ok"}` に戻る |
| http://localhost:3000 | HTTP 200。「英語字幕学習アプリ」と「開発環境が起動しています。」を表示 |

### 既知の問題

- マイグレーションと学習機能は、前回と同じく未実装。
- 検証用 VM の iptables-legacy 設定は、前回の確認時に FORWARD を ACCEPT にしてあり、今回もその状態でコンテナ間通信が通った。
