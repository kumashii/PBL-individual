# 設計書

## 1. システム概要

### 1.1 システム構成

本システムは、Next.js（TypeScript）のフロントエンド、FastAPI（Python）のバックエンド、PostgreSQL（仮）のデータベースを、Docker Compose で結合する Web アプリケーションである。

```
┌─────────────────────────────────────────────────────────────┐
│  ブラウザ                                                    │
│  - 学習画面（埋め込みプレイヤー + 字幕一覧 + 単語ポップアップ）│
│  - 単語帳                                                    │
└───────────────┬─────────────────────────────┬───────────────┘
                │ HTTP                        │ YouTube
                │                             │ 埋め込み再生
                ▼                             ▼
┌───────────────────────────┐     ┌─────────────────────────┐
│  Frontend Container       │     │  YouTube (外部)         │
│  Next.js :3000            │     │  公式埋め込みプレイヤー │
└─────────────┬─────────────┘     └─────────────────────────┘
              │ /api はバックエンドへ転送または直接呼び出し
              ▼
┌───────────────────────────┐     ┌─────────────────────────┐
│  Backend Container        │────▶│  外部API（候補）         │
│  FastAPI :8000            │     │  - 字幕取得ライブラリ    │
│  - 字幕取得・解析          │     │  - 英英辞書API           │
│  - 単語帳 API              │     └─────────────────────────┘
└─────────────┬─────────────┘
              │ SQL
              ▼
┌───────────────────────────┐
│  Postgres Container       │
│  :5432（仮）               │
└───────────────────────────┘
```

フロントエンドは画面表示とプレイヤー制御を担当し、字幕取得・ファイル解析・辞書参照・単語帳の永続化はバックエンドが担当する。

### 1.2 稼働環境と構成

- **ローカル開発（正とする構成）**: Docker Compose でフロントエンド、バックエンド、PostgreSQL の3コンテナを起動する。接続情報は `.env` で管理する。
- **公開環境**: インターネット上への公開予定は未確定（要件定義書 TBD-005）。公開しない場合、本節のローカル構成のみを対象とする。公開する場合のホスティング先・HTTPS・認証は、確定後に追記する。
- **データベース**: PostgreSQL を仮採用する。採用が覆った場合は、本設計のテーブル定義を維持したまま接続先を見直す。

### 1.3 データ更新方針

- スキーマ変更は、バックエンドでマイグレーションツール（Alembic を候補とする）を用いてバージョン管理する。
- ローカルでは Compose 起動時、または明示的なコマンドでマイグレーションを適用できるようにする。
- 接続情報は `.env` で管理し、`.env` はリポジトリに含めない。`.env.example` に変数名とダミー値のみを置く。

---

## 2. データベース設計

ログイン機能（FR-009）は未確定のため、MVP では単一利用者を前提とし、`users` テーブルは置かない。FR-009 が必要になった場合は、`vocabulary_items` 等に `user_id` を追加する。

### 2.1 ER図

```
┌─────────────────────┐       ┌──────────────────────────┐
│ sources             │       │ subtitle_cues            │
├─────────────────────┤       ├──────────────────────────┤
│ id (PK)             │──┐    │ id (PK)                  │
│ source_type         │  │    │ source_id (FK)           │
│ title               │  └───▶│ cue_index                │
│ youtube_video_id    │       │ start_ms                 │
│ original_filename   │       │ end_ms                   │
│ language            │       │ text                     │
│ created_at          │       │ created_at               │
└─────────────────────┘       └──────────────────────────┘
          ▲                              ▲
          │                              │
          └──────────────┐               │
┌─────────────────────┐  │               │
│ vocabulary_items    │  │               │
├─────────────────────┤  │               │
│ id (PK)             │  │               │
│ word                │  │               │
│ definition          │  │               │
│ pronunciation       │  │               │
│ source_sentence     │  │               │
│ source_id (FK)      │──┘               │
│ cue_id (FK)         │──────────────────┘
│ created_at          │
└─────────────────────┘
```

- `sources`: 学習対象（YouTube 動画、またはアップロードした字幕ファイル）
- `subtitle_cues`: 1行分の字幕（開始・終了時刻と本文）
- `vocabulary_items`: 単語帳の1件（単語 + 出典のセリフ）

辞書APIの応答を短期間キャッシュする場合は、将来 `word_cache` テーブルを追加してよい。MVP では必須としない。

### 2.2 テーブル定義

#### sources テーブル

| カラム名 | 型 | NULL | デフォルト | 説明 |
|---------|------|------|-----------|------|
| id | UUID | NO | gen_random_uuid() | 主キー |
| source_type | VARCHAR(20) | NO | - | `youtube` または `file` |
| title | VARCHAR(500) | YES | NULL | 表示名（動画タイトル、またはファイル名） |
| youtube_video_id | VARCHAR(32) | YES | NULL | YouTube の動画ID（`source_type=youtube` のとき必須） |
| original_filename | VARCHAR(500) | YES | NULL | アップロード時のファイル名（`source_type=file` のとき） |
| language | VARCHAR(16) | NO | 'en' | 字幕言語。MVP は英語を想定 |
| created_at | TIMESTAMPTZ | NO | now() | 作成日時 |

**制約**:

- `source_type` は `youtube` / `file` のいずれか
- `source_type=youtube` のとき `youtube_video_id` は NOT NULL
- `youtube_video_id` にはインデックスを張る

**インデックス**:

- PRIMARY KEY (`id`)
- INDEX (`youtube_video_id`)
- INDEX (`created_at`)

#### subtitle_cues テーブル

| カラム名 | 型 | NULL | デフォルト | 説明 |
|---------|------|------|-----------|------|
| id | UUID | NO | gen_random_uuid() | 主キー |
| source_id | UUID | NO | - | 対象ソース（sources.id） |
| cue_index | INTEGER | NO | - | ソース内の並び順（0始まり） |
| start_ms | INTEGER | NO | - | 開始時刻（ミリ秒） |
| end_ms | INTEGER | NO | - | 終了時刻（ミリ秒） |
| text | TEXT | NO | - | 字幕本文 |
| created_at | TIMESTAMPTZ | NO | now() | 作成日時 |

**制約**:

- FOREIGN KEY (`source_id`) REFERENCES `sources(id)` ON DELETE CASCADE
- UNIQUE (`source_id`, `cue_index`)
- `end_ms` >= `start_ms`

**インデックス**:

- PRIMARY KEY (`id`)
- INDEX (`source_id`, `start_ms`)

#### vocabulary_items テーブル

| カラム名 | 型 | NULL | デフォルト | 説明 |
|---------|------|------|-----------|------|
| id | UUID | NO | gen_random_uuid() | 主キー |
| word | VARCHAR(200) | NO | - | 保存した単語 |
| definition | TEXT | YES | NULL | 意味（取得できた場合） |
| pronunciation | VARCHAR(200) | YES | NULL | 発音（取得できた場合） |
| source_sentence | TEXT | YES | NULL | 出典となったセリフ |
| source_id | UUID | YES | NULL | 出典ソース。削除済みなら NULL |
| cue_id | UUID | YES | NULL | 出典の字幕行。削除済みなら NULL |
| created_at | TIMESTAMPTZ | NO | now() | 保存日時 |

**制約**:

- FOREIGN KEY (`source_id`) REFERENCES `sources(id)` ON DELETE SET NULL
- FOREIGN KEY (`cue_id`) REFERENCES `subtitle_cues(id)` ON DELETE SET NULL

**インデックス**:

- PRIMARY KEY (`id`)
- INDEX (`created_at`)
- INDEX (`word`)

---

## 3. API設計

バックエンドは FastAPI をポート 8000 で公開する。フロントエンドからの呼び出しは `/api` 配下に統一する。認証は MVP では設けない（TBD-002）。

エラー時の形式は「7. エラーハンドリング」に従う。

### 3.1 ヘルスチェック

```
GET /api/health
- プロセスの生存確認

Response:
{
  "status": "ok"
}
```

### 3.2 YouTube字幕取得API

```
POST /api/sources/youtube
- YouTube の URL または動画IDから英語字幕を取得し、ソースとして保存する

Request:
{
  "url": "https://www.youtube.com/watch?v=xxxxxxxxxxx"
}

または:

{
  "video_id": "xxxxxxxxxxx"
}

Response:
{
  "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "source_type": "youtube",
  "title": "Example Video Title",
  "youtube_video_id": "xxxxxxxxxxx",
  "language": "en",
  "cue_count": 128,
  "created_at": "2026-11-21T13:00:00+09:00"
}
```

- `url` と `video_id` はいずれか必須。両方ある場合は `video_id` を優先する
- 字幕が取れない場合は `YOUTUBE_TRANSCRIPT_UNAVAILABLE`（後述）を返す
- 入力が不正な場合は `INVALID_REQUEST`

### 3.3 字幕ファイルアップロードAPI

```
POST /api/sources/files
- 字幕ファイル（.srt / .vtt）を解析してソースとして保存する
- Content-Type: multipart/form-data
- フィールド名: file

Response:
{
  "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "source_type": "file",
  "title": "movie.en.srt",
  "original_filename": "movie.en.srt",
  "language": "en",
  "cue_count": 842,
  "created_at": "2026-11-21T13:00:00+09:00"
}
```

- 対応形式以外は `UNSUPPORTED_SUBTITLE_FORMAT`（400）
- サイズ上限（2MB）を超える場合は `FILE_TOO_LARGE`（413）
- 解析失敗は `INVALID_REQUEST`（400）

### 3.4 ソース取得API

```
GET /api/sources/{source_id}
- ソースのメタデータと字幕一覧を取得する

Response:
{
  "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "source_type": "youtube",
  "title": "Example Video Title",
  "youtube_video_id": "xxxxxxxxxxx",
  "original_filename": null,
  "language": "en",
  "created_at": "2026-11-21T13:00:00+09:00",
  "cues": [
    {
      "id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
      "cue_index": 0,
      "start_ms": 1200,
      "end_ms": 3400,
      "text": "Hello, how are you?"
    }
  ]
}
```

- 存在しない ID は `NOT_FOUND`（404）

### 3.5 単語の意味取得API

```
GET /api/dictionary?word=hello
- 単語の意味と発音を取得する（バックエンドが外部辞書APIを呼び出す）

Response:
{
  "word": "hello",
  "pronunciation": "/həˈloʊ/",
  "definitions": [
    "Used as a greeting or to begin a phone conversation."
  ]
}
```

- `word` は必須。空や不正な値は `INVALID_REQUEST`
- 語釈がない場合は `WORD_NOT_FOUND`（404）
- 外部API障害は `EXTERNAL_API_ERROR`（502）
- 候補の外部API: Free Dictionary API。エンドポイントやレスポンス差はサービス層で吸収し、上記の内部形式に正規化する

### 3.6 単語帳API

```
POST /api/vocabulary
- 単語を出典のセリフと一緒に保存する

Request:
{
  "word": "hello",
  "definition": "Used as a greeting or to begin a phone conversation.",
  "pronunciation": "/həˈloʊ/",
  "source_sentence": "Hello, how are you?",
  "source_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "cue_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7"
}

Response:
{
  "id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "word": "hello",
  "definition": "Used as a greeting or to begin a phone conversation.",
  "pronunciation": "/həˈloʊ/",
  "source_sentence": "Hello, how are you?",
  "source_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "cue_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
  "created_at": "2026-11-21T13:05:00+09:00"
}
```

```
GET /api/vocabulary
- 保存済み単語の一覧を、新しい順で取得する

Response:
{
  "items": [
    {
      "id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
      "word": "hello",
      "definition": "Used as a greeting or to begin a phone conversation.",
      "pronunciation": "/həˈloʊ/",
      "source_sentence": "Hello, how are you?",
      "source_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
      "cue_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
      "created_at": "2026-11-21T13:05:00+09:00"
    }
  ]
}
```

```
DELETE /api/vocabulary/{item_id}
- 単語帳の1件を削除する

Response:
{
  "status": "deleted",
  "id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d"
}
```

- 存在しない ID は `NOT_FOUND`（404）
- `source_id` / `cue_id` は省略可（語釈のみ保存する場合など）

---

## 4. モジュール設計

実装のクラス名や分割は、この責務分けを保てば変更してよい。

### 4.1 バックエンド

| モジュール | 責務 |
|------------|------|
| `app.main` | FastAPI アプリケーションの初期化、CORS、ルータ登録 |
| `app.api.sources` | YouTube 字幕取得、ファイルアップロード、ソース取得のエンドポイント |
| `app.api.dictionary` | 単語の意味取得エンドポイント |
| `app.api.vocabulary` | 単語帳の作成・一覧・削除エンドポイント |
| `app.services.youtube_transcript` | URL / 動画IDの正規化と字幕取得（`youtube-transcript-api` 等の差し替え点） |
| `app.services.subtitle_parser` | `.srt` / `.vtt` の解析とミリ秒への変換 |
| `app.services.dictionary` | 外部辞書APIの呼び出しと内部形式への正規化 |
| `app.models` | SQLAlchemy モデル（sources, subtitle_cues, vocabulary_items） |
| `app.schemas` | リクエスト / レスポンスの Pydantic スキーマ |
| `app.database` | DB セッションと接続 |
| `app.config` | 環境変数から設定を読み込む |

外部ライブラリや辞書APIの差し替えは、サービス層の内側に閉じ、API の入出力は変更しない。

### 4.2 フロントエンド

| モジュール | 責務 |
|------------|------|
| `app/page` | トップ画面（URL入力、ファイル選択） |
| `app/study/[sourceId]/page` | 学習画面（プレイヤー、字幕一覧、単語ポップアップ） |
| `app/vocabulary/page` | 単語帳一覧 |
| `components/YoutubePlayer` | YouTube IFrame Player のラップ。再生位置の通知とシーク |
| `components/CueList` | 字幕一覧、現在行のハイライト、行クリック |
| `components/WordPopup` | 意味・発音の表示と保存 |
| `lib/api` | バックエンド API クライアント |

---

## 5. フロントエンド設計

### 5.1 画面構成

画面は3つとする。MVP の導線は「トップ → 学習画面 → 単語ポップアップ / 単語帳」である。

#### トップ画面（`/`）

```
┌─────────────────────────────────────────────┐
│ Header            英語字幕学習アプリ   [単語帳] │
├─────────────────────────────────────────────┤
│ YouTube から学ぶ                              │
│ [ URL または動画IDを入力する          ] [取得] │
│                                             │
│ または、字幕ファイルを読み込む                 │
│ [ ファイルを選択 (.srt / .vtt) ]              │
│                                             │
│ （エラー時はここに理由を表示する）              │
└─────────────────────────────────────────────┘
```

#### 学習画面（`/study/[sourceId]`）

```
┌─────────────────────────────────────────────┐
│ Header   タイトル          [トップ] [単語帳]   │
├──────────────────────┬──────────────────────┤
│ YouTube 埋め込み      │ 字幕一覧              │
│ プレイヤー            │  00:01  Hello, how   │
│                      │         are you?     │
│                      │ ▸00:04  I'm fine.    │  ← 現在行をハイライト
│                      │  00:07  Thank you.   │
│                      └──────────────────────┤
│                                             │
│  （単語クリック時）                           │
│  ┌─────────────────────────────────────┐    │
│  │ hello    /həˈloʊ/                   │    │
│  │ Used as a greeting...               │    │
│  │            [単語帳に保存]  [閉じる]   │    │
│  └─────────────────────────────────────┘    │
└─────────────────────────────────────────────┘
```

- `source_type=file` かつ `youtube_video_id` がない場合は、左側のプレイヤーを出さず、字幕一覧のみを表示する

#### 単語帳画面（`/vocabulary`）

```
┌─────────────────────────────────────────────┐
│ Header                 単語帳        [トップ] │
├─────────────────────────────────────────────┤
│ 単語     意味            出典のセリフ   操作   │
│ hello    Used as a...   Hello, how... [開く] │
│ fine     Good, well...  I'm fine.     [削除] │
└─────────────────────────────────────────────┘
```

- 「開く」は出典の学習画面へ遷移し、可能なら該当行がわかる状態にする
- 件数が 0 のときは、空である旨とトップへの導線を表示する

### 5.2 画面と機能の対応

| 画面 | パス | 利用する機能 |
|------|------|----------------|
| トップ | `/` | FR-001, FR-002 |
| 学習画面 | `/study/[sourceId]` | FR-003, FR-004, FR-005（保存） |
| 単語帳 | `/vocabulary` | FR-005（一覧・削除・出典へ戻る） |

### 5.3 プレイヤーと字幕の同期

- YouTube 公式の IFrame Player API を利用する
- プレイヤーの再生時刻（秒）をミリ秒に変換し、`start_ms <= now < end_ms` の行を現在行とする
- 現在行が変わったらハイライトを更新し、一覧を追従させる
- 行クリック時は、その `start_ms` へ `seekTo` する
- 動画ファイルのダウンロードや、非公式の動画ストリーム取得は行わない

### 5.4 単語の切り出し

- クリックされた語を対象とする（行全体ではない）
- 前後の句読点を除き、辞書引き用に正規化する（大文字小文字の差は辞書側またはサービス層で吸収する）
- フレーズ選択は MVP の対象外とする（単一トークンを基本とする）

---

## 6. セキュリティ設計

### 6.1 認証・認可

- MVP では認証を設けない（単一利用者、ローカル利用を前提とする）
- FR-009 / TBD-002 が「必要」となった場合に、認証方式とユーザー単位の分離を追記する
- 公開（TBD-005）する場合は、認証なしのままインターネットに出さない

### 6.2 入力バリデーション

- YouTube URL / 動画ID: 形式チェック。想定外の文字列は受け付けない
- 字幕ファイル: 拡張子および内容が `.srt` / `.vtt` であること。最大 2MB
- 単語: 最大長 200 文字。空文字は不可
- パスパラメータの UUID 形式チェック

### 6.3 CORS設定

- 許可オリジンはフロントエンドの URL のみとする（ローカルでは `http://localhost:3000`）
- 許可メソッド: `GET`, `POST`, `DELETE`, `OPTIONS`
- 資格情報の扱いが必要になった場合（FR-009 導入時）に再定義する

### 6.4 環境変数管理

- `.env` で管理し、`.gitignore` に `.env` を含める
- リポジトリには `.env.example` のみを置く
- 公開する場合の秘密情報の置き方は、TBD-005 確定後に追記する

---

## 7. エラーハンドリング

### 7.1 API エラーレスポンス形式

```json
{
  "error": {
    "code": "YOUTUBE_TRANSCRIPT_UNAVAILABLE",
    "message": "この動画の英語字幕を取得できませんでした。",
    "details": {}
  }
}
```

### 7.2 エラーコード一覧

| コード | 説明 | HTTPステータス |
|--------|------|---------------|
| INVALID_REQUEST | 不正なリクエスト | 400 |
| UNSUPPORTED_SUBTITLE_FORMAT | 対応していない字幕形式 | 400 |
| FILE_TOO_LARGE | アップロードサイズが上限を超えている | 413 |
| NOT_FOUND | リソースが見つからない | 404 |
| WORD_NOT_FOUND | 単語の語釈が見つからない | 404 |
| YOUTUBE_TRANSCRIPT_UNAVAILABLE | YouTube 字幕を取得できない | 422 |
| EXTERNAL_API_ERROR | 外部API（辞書など）の障害 | 502 |
| INTERNAL_ERROR | 内部エラー | 500 |

フロントエンドは `message` をユーザー向けに表示する。字幕取得失敗時は、ファイル読み込みへの案内を添えてよい。

---

## 8. ログ設計

### 8.1 ログレベル

- DEBUG: 開発時の詳細ログ
- INFO: 通常の動作ログ（起動、ソース作成、外部API呼び出しの開始・終了）
- WARNING: 回復可能な異常（字幕なし、辞書 404、外部APIの一時失敗）
- ERROR: 処理失敗（解析例外、未処理エラー）
- CRITICAL: 起動不能など、致命的な失敗

### 8.2 ログ出力項目

- タイムスタンプ
- ログレベル
- モジュール名
- メッセージ
- スタックトレース（エラー時）

外部へ出すログに、アップロードファイルの全文や秘密情報を含めない。

### 8.3 ログフォーマット

```
[2026-11-21 13:00:00] [INFO] [youtube_transcript] transcript fetched: video_id=xxxxxxxxxxx cue_count=128
[2026-11-21 13:00:05] [WARNING] [youtube_transcript] transcript unavailable: video_id=yyyyyyyyyyy
[2026-11-21 13:01:12] [ERROR] [subtitle_parser] failed to parse file: reason=invalid_timestamp
```

---

## 9. パフォーマンス設計

### 9.1 レスポンスタイム目標

- ヘルスチェック、単語帳一覧、ソース取得（すでに保存済み）: 1秒以内
- 字幕ファイルの解析（2MB 以下）: 数秒以内
- YouTube 字幕取得: 外部ライブラリの応答に依存する。バックエンドはタイムアウトを設ける（目安: 30秒）
- 辞書API: 外部APIの応答に依存する。バックエンドはタイムアウトを設ける（目安: 5秒）

### 9.2 最適化戦略

- `subtitle_cues` は `source_id` + `start_ms` で引けるようにインデックスを置く
- 辞書API はフロントから直接呼ばず、バックエンド経由にする（CORS とエラー正規化のため）
- 字幕一覧の同期は、全行の再描画ではなく現在行の更新を中心にする
- 動画本体は本システムを経由しない（埋め込み再生）

---

## 10. 技術スタック詳細

バージョンは実装着手時の安定版を採用し、確定したら本表を更新する。

### 10.1 バックエンド

| コンポーネント | 技術 | 備考 |
|----------------|------|------|
| 言語 | Python | 3.11 以上を候補とする |
| Web フレームワーク | FastAPI | 課題指定 |
| ASGI サーバ | Uvicorn | |
| ORM | SQLAlchemy | マイグレーションは Alembic を候補とする |
| データベース | PostgreSQL（仮） | Compose で起動 |
| 字幕取得 | youtube-transcript-api（候補） | 非公式。差し替え可能なサービス層に閉じる |
| 字幕解析 | 自前パーサ、または軽量ライブラリ | `.srt` / `.vtt` |
| 辞書参照 | Free Dictionary API（候補） | バックエンドから呼び出す |

### 10.2 フロントエンド

| コンポーネント | 技術 | 備考 |
|----------------|------|------|
| フレームワーク | Next.js（App Router） | 課題指定。TypeScript |
| 言語 | TypeScript | 課題指定 |
| プレイヤー | YouTube IFrame Player API | 公式埋め込み |
| HTTP クライアント | fetch またはこれに準ずるもの | `lib/api` に集約する |

### 10.3 インフラ

| コンポーネント | 技術 | 備考 |
|----------------|------|------|
| コンテナ | Docker | 課題指定 |
| オーケストレーション | Docker Compose | フロント・バック・DB の3サービス |
| 設定 | 環境変数 / `.env` | 秘密情報はリポジトリに含めない |

---

## 11. 設定管理

### 11.1 環境変数

| 変数名 | 説明 | 例 |
|--------|------|-----|
| POSTGRES_USER | PostgreSQL ユーザー名 | app |
| POSTGRES_PASSWORD | PostgreSQL パスワード | （ローカル用のダミー。実値は `.env` のみ） |
| POSTGRES_DB | データベース名 | subtitle_learning |
| POSTGRES_PORT | ホストに公開する Postgres ポート | 5432 |
| DATABASE_URL | バックエンドの接続文字列 | postgresql+psycopg://app:password@db:5432/subtitle_learning |
| BACKEND_PORT | ホストに公開する FastAPI ポート | 8000 |
| FRONTEND_PORT | ホストに公開する Next.js ポート | 3000 |
| FRONTEND_ORIGIN | CORS で許可するオリジン | http://localhost:3000 |
| NEXT_PUBLIC_API_BASE_URL | フロントから見た API のベース URL | http://localhost:8000 |
| DICTIONARY_API_BASE_URL | 辞書APIのベース URL（任意） | （候補サービスの URL。確定後に記入） |
| LOG_LEVEL | ログレベル | INFO |

### 11.2 設定ファイル

- `docker-compose.yml`: 3サービスの定義、ポート、ボリューム、環境変数
- `frontend/Dockerfile`, `backend/Dockerfile`: 各サービスのイメージ
- `.env.example`: 上記変数のひな形
- `.env`: ローカルの実値（コミットしない）

---

## 12. ディレクトリ構造

リポジトリルート（ローカルでは `PBL-individual-2026-11-21` を想定）の構成案を示す。

```
PBL-individual/
├── docker-compose.yml
├── .env.example
├── .gitignore
├── README.md
├── docs/
│   ├── requirements.md
│   ├── design.md
│   └── workflow-rules.md
├── frontend/
│   ├── Dockerfile
│   ├── package.json
│   ├── tsconfig.json
│   └── src/
│       ├── app/
│       │   ├── page.tsx
│       │   ├── layout.tsx
│       │   ├── study/
│       │   │   └── [sourceId]/
│       │   │       └── page.tsx
│       │   └── vocabulary/
│       │       └── page.tsx
│       ├── components/
│       │   ├── YoutubePlayer.tsx
│       │   ├── CueList.tsx
│       │   └── WordPopup.tsx
│       └── lib/
│           └── api.ts
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── alembic.ini
│   ├── alembic/
│   └── app/
│       ├── __init__.py
│       ├── main.py
│       ├── config.py
│       ├── database.py
│       ├── models.py
│       ├── schemas.py
│       ├── api/
│       │   ├── health.py
│       │   ├── sources.py
│       │   ├── dictionary.py
│       │   └── vocabulary.py
│       └── services/
│           ├── youtube_transcript.py
│           ├── subtitle_parser.py
│           └── dictionary.py
└── tests/
    ├── backend/
    └── frontend/
```

実装の進みに合わせてテスト配置やファイル分割を変えてよいが、`docs/` と3コンテナ構成は維持する。

---

## 13. Docker Compose 構成

### 13.1 開発環境（ローカル）

```
┌─────────────────────────────────────────────┐
│  Host Machine                               │
│                                             │
│  ┌───────────────────────────────────────┐  │
│  │  Docker Compose                       │  │
│  │                                       │  │
│  │  ┌────────────┐  ┌────────────┐       │  │
│  │  │ frontend   │  │ backend    │       │  │
│  │  │ Next.js    │  │ FastAPI    │       │  │
│  │  │ :3000      │  │ :8000      │       │  │
│  │  └────────────┘  └─────┬──────┘       │  │
│  │                        │              │  │
│  │                  ┌─────▼──────┐       │  │
│  │                  │ db         │       │  │
│  │                  │ PostgreSQL │       │  │
│  │                  │ :5432      │       │  │
│  │                  └────────────┘       │  │
│  │                                       │  │
│  │  Volume Mounts:                       │  │
│  │  - ./frontend:/app（フロントのソース）   │  │
│  │  - ./backend:/app（バックのソース）     │  │
│  │  - postgres_data（DB 永続化）          │  │
│  └───────────────────────────────────────┘  │
│                                             │
│  Ports Exposed:                             │
│  - 3000:3000（Next.js）                     │
│  - 8000:8000（FastAPI）                     │
│  - 5432:5432（PostgreSQL）                  │
└─────────────────────────────────────────────┘
```

### 13.2 サービス定義（案）

起動の実体は `docker-compose.yml` に置く。概要は次のとおりとする。

```yaml
services:
  frontend:
    build: ./frontend
    ports:
      - "${FRONTEND_PORT:-3000}:3000"
    environment:
      NEXT_PUBLIC_API_BASE_URL: ${NEXT_PUBLIC_API_BASE_URL}
    volumes:
      - ./frontend:/app
    depends_on:
      - backend

  backend:
    build: ./backend
    ports:
      - "${BACKEND_PORT:-8000}:8000"
    environment:
      DATABASE_URL: ${DATABASE_URL}
      FRONTEND_ORIGIN: ${FRONTEND_ORIGIN}
      DICTIONARY_API_BASE_URL: ${DICTIONARY_API_BASE_URL:-}
      LOG_LEVEL: ${LOG_LEVEL:-INFO}
    volumes:
      - ./backend:/app
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16
    ports:
      - "${POSTGRES_PORT:-5432}:5432"
    environment:
      POSTGRES_USER: ${POSTGRES_USER}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
      POSTGRES_DB: ${POSTGRES_DB}
    volumes:
      - postgres_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER} -d ${POSTGRES_DB}"]
      interval: 5s
      timeout: 5s
      retries: 10

volumes:
  postgres_data:
```

- バックエンドは DB のヘルスチェック成功後に起動する
- 開発時はソースをマウントし、ホットリロードを有効にする
- 公開用の Compose または別ホスティングは TBD-005 確定後に追記する

---

## 14. データフロー

### 14.1 YouTube字幕を取得して学習する

1. ユーザーがトップ画面に URL を入力する
2. フロントエンドが `POST /api/sources/youtube` を呼び出す
3. バックエンドが動画IDを正規化し、字幕取得サービスを呼び出す
4. 取得成功時、`sources` と `subtitle_cues` を保存する
5. フロントエンドは返却された `id` で学習画面へ遷移する
6. 学習画面が `GET /api/sources/{id}` で字幕を読み込み、プレイヤーと同期する

### 14.2 字幕ファイルを読み込む

1. ユーザーがファイルを選択する
2. フロントエンドが `POST /api/sources/files` で multipart 送信する
3. バックエンドが形式・サイズを検証し、パーサでキューに変換する
4. `sources` と `subtitle_cues` を保存し、学習画面へ遷移する

### 14.3 単語を調べて保存する

1. ユーザーが字幕内の単語をクリックする
2. フロントエンドが `GET /api/dictionary?word=...` を呼び出す
3. バックエンドが外部辞書APIの応答を正規化して返す
4. ポップアップに意味と発音を表示する
5. 保存時、`POST /api/vocabulary` に単語と出典セリフを渡す
6. 単語帳画面は `GET /api/vocabulary` で一覧する

---

## 15. 未確定事項が設計に与える影響

要件定義書の未確定事項のうち、本設計に関わる扱いを再掲する。いずれも確定するまで勝手に拡張しない。

| ID | 設計上の扱い |
|----|----------------|
| TBD-001（提出期限） | 本設計の範囲は MVP（FR-001〜FR-005）に留める。期限確定後に工程を調整する |
| TBD-002（ログイン） | 認証なし、`users` テーブルなし。必要になったら認証と `user_id` を追加する |
| TBD-003（和訳を MVP に含めるか） | 和訳API・和訳用カラムは設けない。必要になったら追記する |
| TBD-004（ファイル読み込み方式でよいか） | 本設計では FR-002 を含む。不採用となった場合はアップロードAPIと `source_type=file` を外す |
| TBD-005（公開するか） | ローカルの Docker Compose のみを正とする。公開構成は追記する |

PostgreSQL の採用も仮である。変更する場合は、テーブル定義と API を維持したまま接続先を置き換える。

---

## 変更履歴

| バージョン | 日付 | 変更者 | 変更内容 |
|-----------|------|--------|----------|
| 0.1 | 2026-11-21 | Edgar | 初版作成（たたき台。未確定事項を設計へ反映） |
