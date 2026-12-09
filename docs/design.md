# 設計書

## 1. システム概要

### 1.1 システム構成

本システムは、Next.js（TypeScript）のフロントエンド、FastAPI（Python）のバックエンド、PostgreSQL のデータベースを、Docker Compose で結合する Web アプリケーションである。

```mermaid
flowchart TB
    B["ブラウザ<br/>学習画面（埋め込みプレイヤー・字幕一覧・単語ポップアップ）<br/>単語帳 / AI使用回数"]
    F["Frontend コンテナ<br/>Next.js :3000"]
    Y["YouTube（外部）<br/>公式埋め込みプレイヤー"]
    BE["Backend コンテナ<br/>FastAPI :8000<br/>字幕取得・解析 / 単語帳 / 文法解説 API"]
    X["外部資源（候補）<br/>字幕取得ライブラリ（断られたら Supadata） / 英英辞書 API / 英和辞書データ（同梱）<br/>Groq（字幕のカタカナの読みと日本語訳。将来は文法解説）"]
    DB[("Postgres コンテナ<br/>PostgreSQL :5432")]
    B -->|HTTP| F
    B -->|埋め込み再生| Y
    F -->|/api 経由で呼び出し| BE
    BE --> X
    BE -->|SQL| DB
```

フロントエンドは画面表示とプレイヤー制御を担当し、字幕取得・ファイル解析・辞書参照・単語帳の永続化はバックエンドが担当する。字幕のカタカナの読み（Groq、保存して使い回す。FR-010 / FR-012、issue #49）と日本語訳（同じく Groq。FR-007、issue #52）、将来の文法解説（FR-011）もバックエンドが担当する。

### 1.2 稼働環境と構成

- **ローカル開発（正とする構成）**: Docker Compose でフロントエンド、バックエンド、PostgreSQL の3コンテナを起動する。接続情報は `.env` で管理する。
- **公開環境**: stg と本番を、画面は Vercel、API は Render、DB とログインは Neon に置いて公開している（HTTPS、#8）。公開しているので、ログインを必須とする（6.1）。利用者を広げるかは未確定（要件定義書 TBD-005）。

  | | stg | 本番 |
  |---|---|---|
  | もとにするブランチ | `dev` | `main` |
  | 画面（Vercel） | `pbl-individual-stg`（https://pbl-individual-stg.vercel.app） | `pbl-individual-prod`（https://pbl-individual-prod.vercel.app） |
  | API（Render） | `pbl-individual-api-stg` | `pbl-individual-api-prod` |
  | DB（Neon） | stg 用のプロジェクト | `pbl-individual-prod` |

  どれもブランチに push されると自動でデプロイする。Render の API は、起動のたびに `alembic upgrade head` を流す。どのサービスも無料プランで、支払い方法は登録していない。Render の無料のサービスは 15 分使わないと止まり、次に開くと起動に約 1 分かかる。
- **データベース**: PostgreSQL を採用する（2026-11-21 確定）。

### 1.3 データ更新方針

- スキーマ変更は、バックエンドの Alembic でバージョン管理する。
- ローカルでは backend コンテナの起動時に `alembic upgrade head` を実行する。起動中のコンテナへ手動で適用する場合は `docker compose exec backend alembic upgrade head` を使う。
- 接続情報は `.env` で管理し、`.env` はリポジトリに含めない。`.env.example` に変数名とダミー値のみを置く。

---

## 2. データベース設計

ログイン（FR-009、issue #37）に合わせて `users` テーブルを置き、`sources` と `vocabulary_items` に持ち主の `user_id` を持たせる。パスワードは持たない（Neon Auth に任せる）。

### 2.1 ER図

```mermaid
erDiagram
    users ||--o{ sources : "取り込む"
    users ||--o{ vocabulary_items : "保存する"
    sources ||--o{ subtitle_cues : "字幕の行を持つ"
    sources |o--o{ vocabulary_items : "出典の動画"
    subtitle_cues |o--o{ vocabulary_items : "出典のセリフ"
    users {
        UUID id PK
        VARCHAR auth_user_id UK
        VARCHAR email
        VARCHAR name
        VARCHAR display_name
        VARCHAR avatar_animal
        VARCHAR avatar_accessory
        TIMESTAMPTZ created_at
    }
    sources {
        UUID id PK
        UUID user_id FK
        VARCHAR source_type
        VARCHAR title
        VARCHAR youtube_video_id
        VARCHAR original_filename
        VARCHAR language
        TIMESTAMPTZ created_at
    }
    subtitle_cues {
        UUID id PK
        UUID source_id FK
        INTEGER cue_index
        INTEGER start_ms
        INTEGER end_ms
        TEXT text
        TIMESTAMPTZ created_at
    }
    vocabulary_items {
        UUID id PK
        UUID user_id FK
        VARCHAR word
        TEXT definition
        VARCHAR pronunciation
        TEXT source_sentence
        UUID source_id FK
        UUID cue_id FK
        TIMESTAMPTZ created_at
        VARCHAR review_status
        TIMESTAMPTZ last_reviewed_at
    }
    grammar_explanation_cache {
        UUID id PK
        VARCHAR sentence_hash UK
        TEXT sentence_text
        TEXT explanation
        VARCHAR model
        TIMESTAMPTZ created_at
    }
    ai_usage_daily {
        DATE usage_date PK
        INTEGER request_count
        TIMESTAMPTZ updated_at
    }
```

- `users`: アプリの利用者。パスワードは持たず、Neon Auth の利用者 ID（JWT の `sub`）でひもづける（FR-009）
- `sources`: 学習対象（YouTube 動画、またはアップロードした字幕ファイル）。取り込んだ人のもの
- `subtitle_cues`: 1行分の字幕（開始・終了時刻と本文）
- `vocabulary_items`: 単語帳の1件（単語 + 出典のセリフ）。保存した人のもの
- `grammar_explanation_cache`: 文法解説のキャッシュ（FR-011。同じセリフで無料枠を二度使わない）
- `ai_usage_daily`: 日ごとの AI 使用回数（FR-012）

辞書APIの応答を短期間キャッシュする場合は、将来 `word_cache` テーブルを追加してよい。MVP では必須としない。

`cue_katakana` と `ai_usage_daily` はマイグレーション 0006（issue #49）、`cue_translations` は 0007（issue #52）で作った（どちらも字幕の行に付く表なので、ER図には載せていない）。`grammar_explanation_cache` は FR-011 の実装時に追加する。カタカナの読みは当初 CMUdict から単語ごとに作る予定だったが、ネイティブの話し方に近い読みにするため、AI（Groq）で字幕の行ごとに作って保存する形に変えた（オーナーの判断、2026-11-23）。

### 2.2 テーブル定義

#### users テーブル（FR-009）

| カラム名 | 型 | NULL | デフォルト | 説明 |
|---------|------|------|-----------|------|
| id | UUID | NO | gen_random_uuid() | 主キー |
| auth_user_id | VARCHAR(255) | NO | - | Neon Auth の利用者 ID（JWT の `sub`） |
| email | VARCHAR(320) | YES | NULL | 表示用。JWT の `email` |
| name | VARCHAR(200) | YES | NULL | 表示用。JWT の `name` |
| display_name | VARCHAR(20) | YES | NULL | 本人がプロフィールで決めた表示名（FR-013、issue #76）。まだ決めていなければ NULL。マイグレーション 0008 で追加 |
| avatar_animal | VARCHAR(20) | YES | NULL | プロフィールのアイコンの動物の名前（`bear` など。issue #80）。NULL なら選んでいない（頭文字の丸）。マイグレーション 0009 で追加 |
| avatar_accessory | VARCHAR(20) | YES | NULL | アイコンに重ねる小物の名前（`ribbon` など。issue #80）。NULL なら小物なし。マイグレーション 0009 で追加 |
| created_at | TIMESTAMPTZ | NO | now() | 作成日時 |

**制約**:

- UNIQUE (`auth_user_id`)

パスワードの列は置かない。ログインと通行証の発行は Neon Auth に任せる（6.1）。初めて正当な JWT が来たときに行を作り、`email` と `name` はログインのたびに JWT の値に合わせる（正は Neon Auth の側）。`display_name` は本人が決める値なので、ログインしても上書きしない（`name` を使い回さないのはこのため）。`avatar_animal` と `avatar_accessory` に入れてよい値は services（`app.services.profile`）で確かめる。動物や小物を足すたびに制約を作り直さなくて済むよう、CHECK 制約は付けない。Neon が管理する `neon_auth` スキーマは、アプリのマイグレーションで触らない。

マイグレーション（リビジョン `0004_users`）でこの表を作り、`sources` と `vocabulary_items` に `user_id` を足す。制約名は `uq_users_auth_user_id`。ログイン前に保存したデータは誰の分かわからないので、このマイグレーションで `sources`（字幕も一緒に）と `vocabulary_items` を削除してから、`user_id` を NOT NULL にする。

#### sources テーブル

| カラム名 | 型 | NULL | デフォルト | 説明 |
|---------|------|------|-----------|------|
| id | UUID | NO | gen_random_uuid() | 主キー |
| user_id | UUID | NO | - | 取り込んだ人（users.id）。0004 で追加 |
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
- FOREIGN KEY (`user_id`) REFERENCES `users(id)` ON DELETE CASCADE（`fk_sources_user_id_users`）

**インデックス**:

- PRIMARY KEY (`id`)
- INDEX (`youtube_video_id`)
- INDEX (`created_at`)
- INDEX (`user_id`, `created_at`)（`ix_sources_user_id_created_at`。その人の一覧を新しい順に出すため）

最初のマイグレーション（リビジョン `0001_sources`）でこの表を作る。`subtitle_cues` 以降の表は、対応する機能のマイグレーションで追加する。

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

マイグレーション（リビジョン `0002_subtitle_cues`）でこの表を作る。制約名は `fk_subtitle_cues_source_id_sources`、`uq_subtitle_cues_source_id_cue_index`、`ck_subtitle_cues_end_after_start`、インデックス名は `ix_subtitle_cues_source_id_start_ms` とする。本文が空になる行（タグだけの行など）は保存しない。

#### vocabulary_items テーブル

| カラム名 | 型 | NULL | デフォルト | 説明 |
|---------|------|------|-----------|------|
| id | UUID | NO | gen_random_uuid() | 主キー |
| user_id | UUID | NO | - | 保存した人（users.id）。0004 で追加 |
| word | VARCHAR(200) | NO | - | 保存した単語 |
| definition | TEXT | YES | NULL | 意味（取得できた場合） |
| pronunciation | VARCHAR(200) | YES | NULL | 発音（取得できた場合） |
| source_sentence | TEXT | YES | NULL | 出典となったセリフ |
| source_id | UUID | YES | NULL | 出典ソース。削除済みなら NULL |
| cue_id | UUID | YES | NULL | 出典の字幕行。削除済みなら NULL |
| created_at | TIMESTAMPTZ | NO | now() | 保存日時 |
| review_status | VARCHAR(16) | NO | 'unknown' | 復習カードの最後の答え。`unknown`（まだ答えていない）/ `learning`（まだ）/ `known`（覚えた）。0005 で追加（issue #45） |
| last_reviewed_at | TIMESTAMPTZ | YES | NULL | 最後に復習で答えた日時。0005 で追加 |

**制約**:

- CHECK (`review_status` IN ('unknown', 'learning', 'known'))（`ck_vocabulary_items_review_status`）
- FOREIGN KEY (`source_id`) REFERENCES `sources(id)` ON DELETE SET NULL
- FOREIGN KEY (`cue_id`) REFERENCES `subtitle_cues(id)` ON DELETE SET NULL
- FOREIGN KEY (`user_id`) REFERENCES `users(id)` ON DELETE CASCADE（`fk_vocabulary_items_user_id_users`）
- UNIQUE (`user_id`, `word`, `cue_id`)（`uq_vocabulary_items_user_id_word_cue_id`。0004 で `uq_vocabulary_items_word_cue_id` から作り直した）。同じ人が同じ字幕行の同じ単語を二重に保存しない。`cue_id` が NULL の行どうしは重複とみなさない（PostgreSQL の一意制約の扱い）

**インデックス**:

- PRIMARY KEY (`id`)
- INDEX (`created_at`)
- INDEX (`word`)
- INDEX (`user_id`, `created_at`)（`ix_vocabulary_items_user_id_created_at`）

マイグレーション（リビジョン `0003_vocabulary_items`）でこの表を作る。制約名は `fk_vocabulary_items_source_id_sources`、`fk_vocabulary_items_cue_id_subtitle_cues`、`uq_vocabulary_items_word_cue_id`、インデックス名は `ix_vocabulary_items_created_at`、`ix_vocabulary_items_word` とする。`word` は辞書で引くときと同じ形（3.5。小文字、前後の記号なし）で保存する。`definition` には、ポップアップに出した品詞ごとの語釈を、品詞ごとに 1 行（`名詞: 語釈1 / 語釈2`）にして改行でつないで保存する。

マイグレーション（リビジョン `0005_vocabulary_review`）で `review_status` と `last_reviewed_at` を足す。列を足すだけで、既存の行は `unknown` になる。答えの履歴は持たず、最後の答えで上書きする（間隔をあけて出し直す仕組みは入れないとオーナーと決めたため。issue #45）。

#### grammar_explanation_cache テーブル（FR-011 実装時）

| カラム名 | 型 | NULL | デフォルト | 説明 |
|---------|------|------|-----------|------|
| id | UUID | NO | gen_random_uuid() | 主キー |
| sentence_hash | VARCHAR(64) | NO | - | 正規化したセリフのハッシュ（SHA-256 の hex を想定） |
| sentence_text | TEXT | NO | - | キャッシュしたセリフ本文（確認・デバッグ用） |
| explanation | TEXT | NO | - | 生成した文法解説 |
| model | VARCHAR(100) | YES | NULL | 生成に使ったモデル名（例: `gpt-oss-120b`） |
| created_at | TIMESTAMPTZ | NO | now() | 作成日時 |

**制約**:

- UNIQUE (`sentence_hash`)

**インデックス**:

- PRIMARY KEY (`id`)
- UNIQUE INDEX (`sentence_hash`)

セリフの正規化は、前後空白の除去と連続空白の圧縮を基本とする。同一内容とみなしたセリフは、同じハッシュになり、無料枠を再消費しない。

#### cue_katakana テーブル（FR-010、issue #49）

字幕の 1 行のカタカナの読み。AI で一度作ったら保存し、次からは AI を呼ばない。

| カラム名 | 型 | NULL | デフォルト | 説明 |
|---------|------|------|-----------|------|
| cue_id | UUID | NO | - | 主キー。字幕の行（`subtitle_cues.id`） |
| status | VARCHAR(16) | NO | - | `ok`（読みがある）/ `failed`（AI の答えが字幕と合わず、読みを作れなかった。同じ行を何度も頼まないよう残す） |
| chunks | JSONB | NO | `'[]'` | 読みのまとまり。`[{"start": 0, "end": 9, "kana": "ウィ フェイウド"}]`。`start` / `end` は字幕の本文の中の文字の位置 |
| model | VARCHAR(100) | NO | - | 作った AI のモデル名 |
| created_at | TIMESTAMPTZ | NO | now() | 作った日時 |

**制約**:

- PRIMARY KEY (`cue_id`)
- FOREIGN KEY (`cue_id`) REFERENCES `subtitle_cues(id)` ON DELETE CASCADE（`fk_cue_katakana_cue_id_subtitle_cues`）
- CHECK (`status` IN ('ok', 'failed'))（`ck_cue_katakana_status`）

読みは字幕の行に付くので、利用者ごとには分けない（字幕の行はソースを通して持ち主が決まる）。

#### cue_translations テーブル（FR-007、issue #52）

字幕の 1 行の日本語訳。AI で一度作ったら保存し、次からは AI を呼ばない。カタカナ（`cue_katakana`）とは別に頼むので、表も分ける。

| カラム名 | 型 | NULL | デフォルト | 説明 |
|---------|------|------|-----------|------|
| cue_id | UUID | NO | - | 主キー。字幕の行（`subtitle_cues.id`） |
| status | VARCHAR(16) | NO | - | `ok`（訳がある）/ `failed`（AI の答えにこの行の訳が無い、または日本語でなかった。同じ行を何度も頼まないよう残す） |
| text | TEXT | NO | `''` | 訳（300 文字まで。`failed` のときは空） |
| model | VARCHAR(100) | NO | - | 作った AI のモデル名 |
| created_at | TIMESTAMPTZ | NO | now() | 作った日時 |

**制約**:

- PRIMARY KEY (`cue_id`)
- FOREIGN KEY (`cue_id`) REFERENCES `subtitle_cues(id)` ON DELETE CASCADE（`fk_cue_translations_cue_id_subtitle_cues`）
- CHECK (`status` IN ('ok', 'failed'))（`ck_cue_translations_status`）

#### ai_usage_daily テーブル（FR-012、issue #49）

| カラム名 | 型 | NULL | デフォルト | 説明 |
|---------|------|------|-----------|------|
| usage_date | DATE | NO | - | 使用日（日本時間） |
| request_count | INTEGER | NO | 0 | その日に AI を呼んだ回数（保存済みの読みを返したときは含めない） |
| token_count | INTEGER | NO | 0 | その日に使ったトークン数（Groq の無料枠は 1 日のトークン数にも上限があるため、0006 で足した） |
| updated_at | TIMESTAMPTZ | NO | now() | 最終更新日時 |

**制約**:

- PRIMARY KEY (`usage_date`)
- CHECK (`request_count` >= 0)（`ck_ai_usage_daily_request_count`）

日次の上限値は環境変数 `GROQ_DAILY_REQUEST_LIMIT`（既定 800）で持ち、テーブルには持たない。Groq の無料枠は組織（アカウント）ごとなので、利用者ごとには分けず、アプリ全体で 1 日 1 行に数える。

---------|------|------|-----------|------|
| usage_date | DATE | NO | - | 使用日（アプリが動いているタイムゾーン、Asia/Tokyo） |
| request_count | INTEGER | NO | 0 | その日に無料枠を消費した回数（キャッシュヒットは含めない） |
| updated_at | TIMESTAMPTZ | NO | now() | 最終更新日時 |

**制約**:

- PRIMARY KEY (`usage_date`)
- `request_count` >= 0

日次の上限値（目安: 1,000）は環境変数 `GROQ_DAILY_REQUEST_LIMIT` で持ち、テーブルには持たない。ログイン導入前は、日付ごとの 1 行で足りる。

---

## 3. API設計

バックエンドは FastAPI をポート 8000 で公開する。フロントエンドからの呼び出しは `/api` 配下に統一する。

`GET /api/health` を除く API は、ログインが要る（FR-009、6.1）。`Authorization: Bearer <JWT>` が無い・正しくないときは `UNAUTHORIZED`（401）。ソースと単語帳は、ログイン中の人の分だけを扱う。他人のソース・単語を ID で指定したときは、無いときと同じ `NOT_FOUND`（404）にする（403 にすると、その ID があることが伝わるため）。単語帳の出典（`source_id` / `cue_id`）に他人のものを指定したときも、無いときと同じ `INVALID_REQUEST`（400）にする。

| API | ログイン |
|-----|---------|
| `GET /api/health` | 不要（Render のヘルスチェック用） |
| `GET` / `POST /api/sources`、`POST /api/sources/youtube`、`POST /api/sources/files`、`GET` / `DELETE /api/sources/{source_id}` | 必要。本人の分だけ |
| `GET /api/dictionary` | 必要（ログインなしだと外部辞書へのただ乗りの窓口になるため） |
| `GET` / `POST /api/vocabulary`、`DELETE /api/vocabulary/{item_id}`、`POST /api/vocabulary/{item_id}/review` | 必要。本人の分だけ |
| `GET` / `POST /api/sources/{source_id}/katakana` | 必要。本人のソースだけ |
| `GET` / `POST /api/sources/{source_id}/translations` | 必要。本人のソースだけ |
| `GET /api/ai/usage` | 必要（回数はアプリ全体で 1 つ） |
| `GET` / `PUT /api/profile`、`PUT /api/profile/avatar` | 必要。いつもログイン中の本人の分（ID を受け取らないので、他人の分は指定できない） |

エラー時の形式は「7. エラーハンドリング」に従う。

### 3.1 ヘルスチェック

```
GET /api/health
- プロセスの生存と、データベースへの接続を確認する

Response（DB に接続できるとき）: HTTP 200
{
  "status": "ok",
  "db": "ok"
}

Response（DB に接続できないとき）: HTTP 503
{
  "status": "error",
  "db": "error"
}
```

接続確認は `SELECT 1` で行う。ヘルスチェックは生存と DB 到達性を同じキーで返すため、失敗時も「7. エラーハンドリング」の形式にはしない。テーブルが未作成でも、サーバへ接続できれば成功とする。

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

Response: HTTP 201
{
  "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "source_type": "youtube",
  "title": "Example Video Title",
  "youtube_video_id": "xxxxxxxxxxx",
  "original_filename": null,
  "language": "en",
  "created_at": "2026-11-21T13:00:00+09:00",
  "cue_count": 128
}
```

- `url` と `video_id` はいずれか必須。両方ある場合は `video_id` を優先する
- `url` は次の形を受け付ける。`https://` は省略できる。`url` に 11 文字の動画 ID だけを入れてもよい
  - `www.youtube.com/watch?v=ID`（`m.` `music.` も可。ほかのクエリがあってもよい）
  - `youtu.be/ID`
  - `www.youtube.com/shorts/ID`、`/embed/ID`、`/live/ID`、`/v/ID`、`www.youtube-nocookie.com/embed/ID`
- 動画 ID は英数字と `-` `_` の 11 文字とする。`url` は最大 2048 文字、`video_id` は最大 64 文字
- 字幕は、人が付けた英語字幕（`en`、次に `en-US` などの `en-*`）を優先し、無ければ自動生成の英語字幕を使う
- YouTube に断られたときだけ、外部サービス Supadata に頼む（issue #54）。クラウドの IP から取ると起きる
  - 断られ方は 2 通りある。`RequestBlocked`（IP を断られた）と、`YouTubeRequestFailed`（YouTube がエラーの応答を返した。本番で起きた、issue #66）。どちらも Supadata に頼む
  - 動画が無い・字幕が無効・英語が無い・再生の制限、のように理由がはっきりしている断りでは頼まない（無料枠の回数を無駄に使わないため）。YouTube への通信そのものの失敗（`requests` の例外。つながらない、30 秒待っても返らない）でも頼まない。断られたのではなく、30 秒待ったあとにさらに Supadata を待たせることになるため
  - 手元は家庭の回線から取るので断られず、Supadata は呼ばない。stg / 本番では、取り込むたびに Supadata を 1 回使う
  - `GET https://api.supadata.ai/v1/transcript`（`url` に動画の URL、`lang=en`、`text=false`、`mode=native`）。キーはヘッダー `x-api-key`。`mode=native` は、すでにある字幕だけを使う指定で、AI での書き起こし（1 分で 2 回分）はしない
  - 答えは行ごとの `text`・`offset`・`duration`（ミリ秒）と、字幕の言語 `lang`。英語が無いと別の言語を返すので、`lang` が `en` / `en-*` でなければ「英語の字幕がありません」にする
  - 長い動画で `202` と `jobId` が返ったときは、`GET /v1/transcript/{jobId}` を 1 秒おきに見に行き、合わせて 60 秒まで待つ
  - 返ってきた字幕は、YouTube から直接取ったときと同じく一文ずつの行にまとめる（下記）。2026-11-24 の試しでは、同じ動画で 153 行が返り、110 行にまとまった（直接取ったときと同じ）
  - キー（`SUPADATA_API_KEY`）が無いときは Supadata を呼ばない。`RequestBlocked` なら「接続が一時的に制限されています」、`YouTubeRequestFailed` なら「字幕を取得できませんでした」を返す
  - Supadata の無料プランは月 100 回。使い切ると次の月まで取れない（自動の課金は無い）
- タイトルは YouTube の oEmbed（`https://www.youtube.com/oembed`。無料・キー不要）で取る。取れないときは動画 ID をタイトルにする。タイトルが取れなくても取り込みは失敗にしない
- 同じ動画を 2 回取り込んだときは、別のソースとして保存する（一意の制約はない）
- 字幕の本文は、改行を空白に直し、タグを除き、`&amp;` などの文字参照を戻す。時刻は秒からミリ秒に直す
- YouTube の字幕は、保存する前に一文ずつの行にまとめ直す（issue #30）。自動生成の字幕も、人が付けた字幕も対象にする。字幕ファイル（3.3）はまとめ直さず、ファイルの区切りのまま保存する
  - 行をつなげてから、文末（`.` `?` `!` `…`。後ろの `"` `)` などは無視する）で切り直す。`Mr.` `Dr.` `e.g.` `U.S.` などの略語では切らない
  - 句読点の無い字幕のため、行と行の間が 2 秒以上空いたら、文末が無くても切る。`[Music]` のような音だけの行は、前後とつなげず 1 行のまま残す
  - 160 文字を超える一文は、なるべく同じ長さの切れ端に分ける。目標の長さの近くに読点（`,` `;` `:`）があればそこで切る
  - 行の途中で文が終わるときは、その位置の時刻が字幕に無い。行の時間を文字数の割合で配って見積もる。自動生成字幕は行の終了時刻が次の行の途中まで重なるので、見積もりでは次の行の開始をその行の終わりとみなす
  - 文が行の終わりで終わるときは、元の行の終了時刻を使う。もともと一文ずつの字幕は、本文も時刻も変わらない
  - 取り込み済みのソースは作り直さない。一文ずつで見たいときは取り込み直す（単語帳の出典の行が変わらないようにするため）
  - 例: 自動生成字幕の 153 行が 110 行になった（verification-log の issue #30）
- 入力が不正な場合は `INVALID_REQUEST`（400）。このとき YouTube には接続しない
- 字幕が取れない場合は `YOUTUBE_TRANSCRIPT_UNAVAILABLE`（422）。`message` は原因ごとに変える

| 原因 | message |
|------|---------|
| 動画が無い・非公開 | 動画が見つかりません。URL が正しいか、動画が公開されているか確認してください。 |
| 字幕が無効 | この動画は字幕が無効になっています。字幕ファイルを読み込んでください。 |
| 英語の字幕が無い | この動画には英語の字幕がありません。 |
| 年齢制限・再生制限 | この動画は再生の制限があるため、字幕を取得できません。 |
| YouTube に止められ、Supadata のキーが無い | YouTube への接続が一時的に制限されています。時間をおいて試すか、字幕ファイルを読み込んでください。 |
| Supadata で、字幕がまったく無い | この動画には字幕がありません。字幕ファイルを読み込んでください。 |
| Supadata の月の回数を使い切った | 今月の YouTube の字幕の取り込みは、上限の回数に達しました。来月まで待つか、字幕ファイルを読み込んでください。 |
| 通信の失敗など、その他 | YouTube から字幕を取得できませんでした。時間をおいて試すか、字幕ファイルを読み込んでください。 |

Supadata の答えは、次のように上の表に当てはめる。`206`（字幕が無い）→ 字幕がまったく無い、`404` → 動画が無い、`403` → 再生制限、`429` で `details` が「Plan usage limit」→ 月の回数切れ、それ以外（キーの誤り、1 秒あたりの上限、つながらない、60 秒待っても終わらない、など）→ その他。

### 3.3 字幕ファイルアップロードAPI

```
POST /api/sources/files
- 字幕ファイル（.srt / .vtt）を解析してソースとして保存する
- Content-Type: multipart/form-data
- フィールド名: file

Response: HTTP 201
{
  "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "source_type": "file",
  "title": "movie.en.srt",
  "youtube_video_id": null,
  "original_filename": "movie.en.srt",
  "language": "en",
  "created_at": "2026-11-21T13:00:00+09:00",
  "cue_count": 842
}
```

- 形式は拡張子（大文字・小文字は区別しない）で決める。`.srt` / `.vtt` 以外は `UNSUPPORTED_SUBTITLE_FORMAT`（400）
- サイズ上限は 2MB（2,097,152 バイト）。超える場合は `FILE_TOO_LARGE`（413）
- `title` と `original_filename` には、パスの部分を除いたファイル名を入れる（500 文字まで）
- 文字コードは UTF-8（BOM があってもよい）。UTF-8 として読めない場合は `INVALID_REQUEST`（400）
- 解析失敗は `INVALID_REQUEST`（400）。次の場合を解析失敗とする
  - 時刻の行が無い、または形が正しくない（SRT は `00:00:01,000`、VTT は `00:00:01.000` または `00:01.000`）
  - 終了時刻が開始時刻より前
  - `.vtt` の先頭が `WEBVTT` でない
  - 字幕の行が 1 つも無い
- 解析では、番号行（SRT）、キューの識別子・`NOTE`・`STYLE`・`REGION`・位置の指定（VTT）を読み飛ばす。本文のタグ（`<i>`、`<v Name>` など）と `{\an8}` のような位置指定を除き、改行は空白に直す
- `file` フィールドが無い場合は `INVALID_REQUEST`（400）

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

- `cues` は `cue_index` の順に並べる
- 存在しない ID は `NOT_FOUND`（404）
- ID が UUID の形でない場合は `INVALID_REQUEST`（400）

```
DELETE /api/sources/{source_id}
- ソースを消す（issue #40。E2E で取り込んだ字幕を片付けるために足した。画面にはまだ削除のボタンを置いていない）

Response:
{
  "status": "deleted",
  "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6"
}
```

- 字幕の行（`subtitle_cues`）と、その行のカタカナ・訳（`cue_katakana` / `cue_translations`）は、DB の `ON DELETE CASCADE` で一緒に消える
- 単語帳の語は消さない。出典（`source_id` / `cue_id`）だけが空になる（`ON DELETE SET NULL`）。単語帳では「出典の字幕は削除されています」と出る
- 存在しない ID・他人のソースは `NOT_FOUND`（404）。ID が UUID の形でない場合は `INVALID_REQUEST`（400）

### 3.5 単語の意味取得API

```
GET /api/dictionary?word=hello
- 単語の日本語の意味と発音を取得する（日本語の意味は同梱の英和辞書、発音と英語の語釈は外部辞書API）

Response:
{
  "word": "hello",
  "pronunciation": "/həˈləʊ/",
  "meanings": [
    {
      "part_of_speech": "interjection",
      "definitions": [
        "A greeting used when answering the telephone."
      ]
    }
  ],
  "japanese_meanings": [
    "(電話の応答で)もしもし;(あいさつ・呼びかけ・驚きの声などに用いて)こんにちは,やあ,おい,ちょっと,おや,まあ",
    "こんにちは(やあ,おいなど)という呼びかけ(あいさつ)"
  ],
  "base_form": null,
  "inflection": null
}
```

- `word` は必須。受け取った語は、前後の空白と記号を外し、小文字にし、`’` を `'` に置き換えてから引く（例: `Hello,` → `hello`、`don’t` → `don't`）
- 整形後に英字だけ（`I'm` のように間にアポストロフィを挟んだ形を含む）、64 文字以内でなければ `INVALID_REQUEST`（400）。数字や空の値も同じ。このときは外部APIを呼ばない
- `japanese_meanings` は英和辞書 EJDict（パブリックドメイン CC0。`backend/app/data/` に同梱）の日本語の意味。EJDict の区切り（` / `）ごとに 1 件、最大 5 件。訳語を囲む `『』` は外す。`=them` のような参照は「「them」と同じ」にする。載っていなければ空の配列（issue #34）
  - 見出しは小文字にして引く。`colour, color` のようにカンマで並んだ綴り違いは、どの綴りでも引ける。小文字にすると重なる見出し（`I` と `i`）は両方の意味を出し、同じ意味は 1 回だけにする
  - EJDict は活用形（`ran` →「runの過去形」）や短縮形（`I'm` →「I amの短縮形」）も載せている
  - データは最初に引いたときに一度だけメモリへ読み込む（約 0.4 秒、約 16MB）
- 英和辞書と英英辞書のどちらにも無い場合は `WORD_NOT_FOUND`（404）。外部APIが 200 でも語釈が空なら、英英辞書には無い扱いにする
- 英和辞書に載っていれば、外部APIにつながらなくても 200 を返す。このとき `pronunciation` は `null`、`meanings` は空の配列
- 変化形（issue #43）: 英和辞書にそのままの形で無い語は、語尾を外した元の形で英和辞書を引き直す（`app.services.inflection`）
  - 外す語尾と順番: `-s` → `-ies`（→ `-y`）→ `-es` → `-d` → `-ied`（→ `-y`）→ `-ed` → 子音を重ねた `-ed`（`stopped` → `stop`）→ `-ing` → `-ing`（→ `-e`）→ 子音を重ねた `-ing`。外すだけの候補を先にする（`died` を `dy` ではなく `die` にするため）。元の形が 2 文字未満の候補は使わない。最初に英和辞書で見つかった候補を使う
  - 見つかったら `base_form` に元の形、`inflection` に変化の名前（`複数形・3人称単数` / `過去形・過去分詞` / `-ing形`）を入れる。そのままの形で引けたときと、どの候補にも無いときは、どちらも `null`
  - `-ed` / `-ing` では、動詞の意味（う段の音で終わる意味。補足の《…》や (…) は除いて見る）を前に出してから 5 件に絞る。`work` は名詞の意味が先に並び、`worked` に「仕事」と出てしまうため
  - `-ed` では、言い換え（`,` と `;` で区切られた部分）のうち「〜する」で終わるものだけを「〜した」にする（`失敗する,しくじる` → `失敗した,しくじる`）。ほかの動詞は変わり方がばらばらで、機械的に変えると誤った日本語が出やすいので変えない
  - 比較級（`-er` / `-est`）は扱わない（`teacher` のような名詞と見分けにくいため）。`ran` のような不規則な変化は、もともと英和辞書に載っている
  - `word`・`pronunciation`・`meanings` は、押した語（`failed`）のまま英英辞書で引く（`fail` の発音は `failed` の発音ではないため）
- `'s` で終わる語（`world's`、`it's`）が英和辞書にも英英辞書にも無いときは、`'s` を外して 1 回だけ引き直す。英英辞書につながらなかったときも、`'s` を外した語を英和辞書で引いてからエラーにするかを決める（英英辞書は 2 回目を呼ばない）。応答の `word` は実際に引けた語（`world`）にする
- 外部APIの接続失敗、タイムアウト（5 秒）、404 以外のエラー、想定しない応答は、英和辞書にも無い語のときだけ `EXTERNAL_API_ERROR`（502）
- `pronunciation` は、見出しの `phonetic`、無ければ `phonetics` の中で最初に文字のあるもの。どちらも無ければ `null`
- `meanings` は品詞ごとにまとめ、辞書に出てきた順に並べる。語源ごとに見出しが分かれていても、同じ品詞は 1 つにまとめる。語釈は品詞ごとに最大 3 件
- 外部API: Free Dictionary API（`https://api.dictionaryapi.dev/api/v2/entries/en/{word}`。無料、登録不要）。エンドポイントやレスポンス差はサービス層で吸収し、上記の内部形式に正規化する
- 辞書の応答はキャッシュしない（2.1 の `word_cache` は将来の検討）
- カタカナの読みは、単語の意味取得 API には載せない。字幕の行ごとに 3.7 の API で作る（issue #49）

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
  "created_at": "2026-11-21T13:05:00+09:00",
  "review_status": "unknown",
  "last_reviewed_at": null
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
      "created_at": "2026-11-21T13:05:00+09:00",
      "review_status": "known",
      "last_reviewed_at": "2026-11-23T10:00:00+09:00"
    }
  ]
}
```

```
POST /api/vocabulary/{item_id}/review
- 復習カードの答えを記録する（FR-006、issue #45）

Request:
{
  "result": "known"
}

Response: 単語帳の 1 件（POST /api/vocabulary の応答と同じ形。review_status と last_reviewed_at が更新される）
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

- 存在しない ID は `NOT_FOUND`（404）。UUID の形でない ID は `INVALID_REQUEST`（400）
- `source_id` / `cue_id` は省略可（語釈のみ保存する場合など）。`definition` / `pronunciation` も省略でき、辞書に無い単語も意味なしで保存できる。空の文字列は NULL にする
- `word` は 3.5 と同じ規則で整形して保存する。英字でない語や、整形したあとで 64 文字を超える語は `INVALID_REQUEST`（辞書と同じ上限）。整形する前の文字列は 200 文字まで受け付ける（列の長さ）。`definition` と `source_sentence` は 5000 文字まで
- `cue_id` があれば、その字幕行が存在すること、`source_id` もあればその行がそのソースのものであることを確かめる。合わなければ `INVALID_REQUEST`。`cue_id` だけ渡されたときは、`source_id` を字幕行から埋める（単語帳から学習画面へ戻るため）
- 同じ `word` と `cue_id` がすでにあるときは、新しく保存せず、すでにある 1 件を HTTP 200 で返す（エラーにしない）。新しく保存したときは HTTP 201
- 一覧は `created_at` の新しい順、同じ時刻なら `id` の降順。件数が少ない単一利用者の MVP のため、ページ分けはしない
- 復習の答え（`POST /api/vocabulary/{item_id}/review`）の `result` は `known`（覚えた）か `learning`（まだ）だけ。`unknown` や知らない値、知らない項目は `INVALID_REQUEST`（400）。存在しない ID と他人の単語は `NOT_FOUND`（404）。何度答えても最後の答えで上書きし、`last_reviewed_at` を今の時刻にする

### 3.6.1 プロフィールAPI（FR-013、issue #76）

```
GET /api/profile
- ログイン中の本人の表示名と、学習の記録を返す

Response:
{
  "email": "user@example.com",
  "display_name": "山田 太郎",
  "avatar": { "animal": "cat", "accessory": "glasses" },
  "accessories": [
    { "key": "ribbon", "unlocked": true, "requirement_kind": null, "requirement_count": 0 },
    { "key": "glasses", "unlocked": true, "requirement_kind": "vocabulary", "requirement_count": 30 },
    { "key": "headphones", "unlocked": false, "requirement_kind": "known", "requirement_count": 50 },
    "...（ベレー帽、マフラー、王冠）"
  ],
  "stats": {
    "vocabulary_count": 58,
    "reviewed_count": 42,
    "known_count": 30,
    "learning_count": 12,
    "unreviewed_count": 16,
    "weeks": [
      { "week_start": "2026-10-19", "saved": 3, "total": 3 },
      "...（8 週ぶん。古い週から）",
      { "week_start": "2026-12-07", "saved": 14, "total": 58 }
    ]
  }
}
```

```
PUT /api/profile
- 表示名を保存する

Request:
{ "display_name": "山田 太郎" }

Response: GET /api/profile と同じ形
```

- `display_name` は前後の空白を除いて 1〜20 文字。文字数はコードポイントで数える（絵文字も 1 文字）。改行などの制御文字は入れられない。だめなときは `INVALID_REQUEST`（400）で、`message` に理由（「名前を入力してください。」「名前は 20 文字以内にしてください。」「名前に使えない文字が含まれています。」）を入れる。知らない項目も `INVALID_REQUEST`
- 記録は `vocabulary_items` から数える。新しい表や記録は足さない（issue #76）
  - `reviewed_count`: `review_status` が `known` か `learning` の数（復習で一度でも答えた数）。`unreviewed_count` は `unknown` の数
  - `weeks`: 今週を含む最近 8 週。週は日本時間（+9 時間で固定。夏時間が無いため）の月曜日から数える。`saved` はその週に保存した数、`total` はその週の終わりまでに保存した数（8 週より前の単語も含む）
  - 単語帳から消した単語は行が残らないので、どちらにも数えない。日ごとの復習の回数は、答えの履歴を持たないので出さない（オーナーの判断）
- 件数が少ない単一利用者の MVP のため、保存日時は本人の分を全部読み、週の数は services で数える

```
PUT /api/profile/avatar
- アイコンの動物と小物を保存する（issue #80）

Request:
{ "animal": "cat", "accessory": "glasses" }

Response: GET /api/profile と同じ形
```

- `animal` は `bear`・`cat`・`dog`・`rabbit`・`panda`・`penguin`・`fox`・`owl`・`frog`・`koala`・`chick`・`hamster` のどれか、または null（選んでいない。頭文字の丸）。`accessory` は `ribbon`・`glasses`・`headphones`・`beret`・`scarf`・`crown` のどれか、または null
- `animal` と `accessory` は、どちらも省略できない（省略すると `INVALID_REQUEST`）。省略を null と同じに扱うと、動物だけ送ったときに保存済みの小物が黙って消えるため。未設定に戻すときは null をはっきり送る
- 用意していない名前は「用意していない動物です。」「用意していない小物です。」、まだ使えない小物は「この小物はまだ使えません。」で `INVALID_REQUEST`（400）。知らない項目も `INVALID_REQUEST`
- 小物が使えるようになる条件（ごほうび）は `app.services.profile` の `ACCESSORY_RULES` に置く。リボンは最初から、メガネは単語帳の単語数 30、ヘッドホン・ベレー帽・マフラー・王冠は覚えた数 50・100・200・500（オーナーが決めた）
- 条件は、そのときの数（`stats` と同じ数え方）で判定する。新しい記録は足さない。保存したあとで覚えた数が条件を下回ったら、`avatar.accessory` は null で返す（保存した値は残すので、数が戻れば、また付いて見える）
- 画面（Vercel）は API（Render）より先に新しくなるので、デプロイの間は古い API が `avatar` と `accessories` を返さないことがある。画面（`lib/api`）は、無いときは未設定（動物も小物もなし、小物の一覧は空）として埋め、止まらないようにする

### 3.7 字幕のカタカナの読みAPI（FR-010、issue #49）

```
GET /api/sources/{source_id}/katakana
- 保存してある読みを返す。AI は呼ばない

POST /api/sources/{source_id}/katakana
- 指定した字幕の行（20 行まで）の読みを返す。まだ無い行だけを、1 回で AI（Groq）に頼んで作り、保存する

Request:
{ "cue_ids": ["7c9e6679-7425-40de-944b-e07fc1f90ae7", "..."] }

Response（GET / POST とも）:
{
  "items": [
    {
      "cue_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
      "status": "ok",
      "chunks": [
        { "start": 0, "end": 9, "kana": "ウィ フェイウド" },
        { "start": 10, "end": 18, "kana": "トゥー マニ" }
      ]
    }
  ]
}
```

- ログイン必須。他人のソースは `NOT_FOUND`（404）
- `cue_ids` は 1〜20 件。空・21 件以上・知らない項目は `INVALID_REQUEST`（400）。そのソースに無い行が混ざっていても `INVALID_REQUEST`（どの行かは伝えない）
- まだ無い行があれば、AI を呼ぶ前に今日の回数を数える。上限（`GROQ_DAILY_REQUEST_LIMIT`）に達していれば `AI_QUOTA_EXCEEDED`（429）で、AI は呼ばない
- Groq の 1 分あたりの上限に当たったら `AI_RATE_LIMITED`（429。message に待つ秒数）。キーが無い・つながらない・JSON でない答えは `EXTERNAL_API_ERROR`（502）。どの失敗でも、読みも回数も残さない（入口が確定しないため）
- AI への指示: ネイティブの話し方のつながり（つなげる、弱く読む、t が ラ行になる、語尾の L が ウ になる など）の決まりと例を渡し、行を 1〜4 語のまとまりに分け、まとまりの英文は字幕から一字も変えずに写すよう頼む。`response_format` は `json_object`、`reasoning_effort` は `low`（medium では JSON の形を崩すことがあった）、`temperature` は 0.2
- AI の答えのまとまりは、字幕の本文の中の位置（`start` / `end`）に直して保存する。字幕の `’` と改行は、AI の `'` と空白と同じとみなして探す。大文字・小文字の違いは許す。単語の途中で区切る・本文に無い英文があるときは、その行を `failed` にし、読みは付けない（画面の単語が崩れるため）
- 読みは、カタカナ・長音・中黒・空白だけを残す（AI がときどき付ける「.」や「(ト)」は外す）
- 2026-11-23 の実測: 20 行で約 2,100 トークン、3〜4 秒。20 行とも本文に合った。無料枠（1 日 20 万トークン）なら 1 日に約 2,000 行

### 3.8 文法解説API（FR-011 / FR-012 実装時）

```
POST /api/explanations/grammar
- セリフの文法解説を返す。キャッシュがあればそれを使い、なければ無料枠の AI API で生成する

Request:
{
  "sentence": "Hello, how are you?",
  "cue_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7"
}

Response:
{
  "sentence": "Hello, how are you?",
  "explanation": "Hello, how are you? は相手の調子を尋ねる疑問文です。...",
  "cached": false,
  "model": "gpt-oss-120b",
  "usage": {
    "date": "2026-11-21",
    "used": 4,
    "limit": 1000
  }
}
```

- `sentence` は必須。`cue_id` は省略可
- キャッシュに当たった場合は `cached` を `true` とし、`used` は増やさない
- キャッシュがなく、当日の使用回数が上限に達している場合は `AI_QUOTA_EXCEEDED`（429）。AI は呼び出さない
- 外部 AI API の障害は `EXTERNAL_API_ERROR`（502）
- 第一候補は Groq の `gpt-oss-120b`。モデル名は環境変数で切り替えられるようにする

### 3.9 AI 使用状況API（FR-012 実装時）

```
GET /api/ai/usage
- 本日の AI 使用回数と上限を返す

Response:
{
  "date": "2026-11-21",
  "used": 4,
  "limit": 1000,
  "remaining": 996
}
```

- `remaining` は `max(limit - used, 0)` とする
- 回数は AI を呼んだ回数（保存済みの読みを返したときは数えない）。日の区切りは日本時間
- フロントエンドは、学習画面でカタカナか日本語訳をオンにしたとき、字幕の欄の右上に `AI ◯/◯` と小さく出す（issue #49、#52、#68）。回数はカタカナと日本語訳で共通

### 3.9.1 字幕の日本語訳API（FR-007、issue #52）

```
GET /api/sources/{source_id}/translations
- 保存してある訳を返す。AI は呼ばない

POST /api/sources/{source_id}/translations
- 指定した字幕の行（20 行まで）の訳を返す。まだ無い行だけを、1 回で AI（Groq）に頼んで作り、保存する

Request:
{ "cue_ids": ["7c9e6679-7425-40de-944b-e07fc1f90ae7", "..."] }

Response（GET / POST とも）:
{
  "items": [
    { "cue_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7", "status": "ok", "text": "何度も失敗した。" }
  ]
}
```

- ログイン必須、`cue_ids` の決まり、エラー（`NOT_FOUND`、`INVALID_REQUEST`、`AI_QUOTA_EXCEEDED`、`AI_RATE_LIMITED`、`EXTERNAL_API_ERROR`）、失敗したときに訳も回数も残さないことは、カタカナ（3.7）と同じ。1 日の回数はカタカナと共通に数える
- カタカナとは別に頼む（オーナーの判断）。まとめると、使わない方の分までトークンを使い、答えの形が崩れたときに両方作れなくなるため
- AI への指示: 番号つきの行を 1 行ずつ、自然な話し言葉の日本語に訳すよう頼む。頼む行の前後 2 行を「文脈」として添える（訳はさせない）。行は文の途中で切れることがあるので、次の行の分は次の行に残し、ほかの行の意味をくり返さないよう頼む。`response_format` などの設定はカタカナと同じ
- 答えに行の訳が無い・日本語（ひらがな・カタカナ・漢字）が 1 文字も無いときは、その行を `failed` にする。空白と改行は 1 つの空白にまとめ、300 文字で切る
- 2026-11-23 の実測: 20 行（前後の文脈つき）で約 1,700〜1,800 トークン、3 秒。最初の指示では、2 行にまたがる文で前の行に次の行の分まで訳を入れたので、「次の行の分は次の行に残す」を足した

### 3.10 仮のソース作成・一覧（疎通確認）

画面から DB へ保存し、一覧を画面に戻すための仮 API である。字幕の取得やファイルの解析は行わない。YouTube 字幕（3.2）とファイルアップロード（3.3）は、この API とは別の API である。仮の API とそのテストは、当面そのまま残す。

```
POST /api/sources
- 表示名（title）だけを sources に保存する

Request:
{
  "title": "仮のタイトル"
}

Response: HTTP 201
{
  "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "source_type": "file",
  "title": "仮のタイトル",
  "youtube_video_id": null,
  "original_filename": null,
  "language": "en",
  "created_at": "2026-11-21T10:16:59.692305Z"
}
```

- `title` は必須。前後の空白は除き、空なら `INVALID_REQUEST`（400）
- 空白を除いた長さが 500 文字を超える場合も `INVALID_REQUEST`（400）
- リクエストの形が JSON として不正な場合も `INVALID_REQUEST`（400）。形式は「7. エラーハンドリング」に従う
- 保存する `source_type` は `file` とする。`youtube` は `youtube_video_id` が必須であり、表示名だけでは満たせない。ファイルの実体はこの API では受け取らない
- `language` は `en`。`youtube_video_id` と `original_filename` は NULL
- `created_at` は ISO 8601 で返す。データベースの時刻が UTC のときは末尾が `Z` になる

```
GET /api/sources
- 保存済みソースを、作成日時の新しい順で返す

Response:
{
  "items": [
    {
      "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
      "source_type": "file",
      "title": "仮のタイトル",
      "youtube_video_id": null,
      "original_filename": null,
      "language": "en",
      "created_at": "2026-11-21T10:16:59.692305Z"
    }
  ]
}
```

- 0 件のときは `items` が空配列
- 同じ `created_at` のときは `id` の降順で並べる

---

## 4. モジュール設計

実装のクラス名や分割は、この責務分けを保てば変更してよい。

### 4.1 バックエンド

| モジュール | 責務 |
|------------|------|
| `app.main` | FastAPI アプリケーションの初期化、CORS、ルータ登録 |
| `app.api.deps` | 入口で共通に使う依存。`current_user` が `Authorization: Bearer` の JWT を確かめ、ログイン中の利用者を返す（初めての人は `users` に作って確定する） |
| `app.api.sources` | ソースのエンドポイント。仮の作成と一覧、YouTube 字幕の取り込み、字幕ファイルの取り込み、ソースの取得 |
| `app.api.dictionary` | 単語の意味取得エンドポイント |
| `app.api.vocabulary` | 単語帳の作成・一覧・削除と、復習の答えの記録のエンドポイント |
| `app.api.katakana` | 字幕のカタカナの読みと、AI の使用回数のエンドポイント（issue #49） |
| `app.api.translation` | 字幕の日本語訳のエンドポイント（issue #52） |
| `app.api.explanations` | 文法解説エンドポイント（FR-011 実装時） |
| `app.api.ai_usage` | AI 使用状況エンドポイント（FR-012 実装時） |
| `app.services.youtube_transcript` | URL / 動画IDの正規化と字幕取得（`youtube-transcript-api` 等の差し替え点）。YouTube に断られたときは `app.services.supadata` に頼む |
| `app.services.supadata` | Supadata に字幕を頼む（issue #54）。202 のときの待ち合わせ、答えの読み取り、失敗の理由分け |
| `app.services.subtitle_parser` | `.srt` / `.vtt` の解析とミリ秒への変換 |
| `app.services.sentence_cues` | 字幕の行を一文ずつにまとめ直し、時刻を引き継ぐ（YouTube の字幕の取り込みで使う） |
| `app.services.dictionary` | 語の整形、外部辞書APIの呼び出しと内部形式への正規化、英和辞書と合わせて 1 つの結果にする |
| `app.services.ejdict` | 同梱の英和辞書 EJDict（`app/data/ejdict.tsv.gz`）の読み込みと、日本語の意味の取り出し |
| `app.services.inflection` | 変化形（`failed`、`friends`）の元の形の候補を作り、英和辞書で引き直す。「〜する」を「〜した」にする（issue #43） |
| `app.services.auth` | Neon Auth の JWT の確認（EdDSA、`iss` / `aud`、期限、JWKS のキャッシュ）と、`sub` での `users` のひもづけ |
| `app.services.sources` | ソースの一覧と取得（持ち主の分だけ。他人の分は無いときと同じ扱い） |
| `app.api.profile` | プロフィールのエンドポイント。表示名の取得・保存と、学習の記録（issue #76）。アイコンの保存（issue #80） |
| `app.services.profile` | 表示名の確かめと保存、単語帳から学習の記録（数と週ごとの数）を数える（issue #76）。アイコンの動物と小物の一覧、小物の条件、確かめと保存（issue #80） |
| `app.services.vocabulary` | 単語帳の保存（単語の整形、出典の確認、二重保存の判定）・一覧・削除と、復習の答えの記録（`record_review`）。commit はせず、入口の `app.api.vocabulary` が確定する |
| `app.services.katakana` | 字幕の行のカタカナの読みを AI に頼んで保存する。AI への指示、答えと本文の突き合わせ、読みの整え方（issue #49） |
| `app.services.translation` | 字幕の行の日本語訳を AI に頼んで保存する。AI への指示（前後の文脈つき）、訳の整え方（issue #52） |
| `app.services.groq_client` | Groq の chat completions を requests で呼ぶ。キーが無い・つながらない・1 分の上限を、それぞれの例外にする |
| `app.services.ai_usage` | AI を呼んだ回数を 1 日ごとに数え、上限で止める（FR-012） |
| `app.services.grammar` | 文法解説の生成（Groq 等）とキャッシュ参照（FR-011 実装時） |
| `app.services.ai_usage` | 日次の使用回数の取得・加算と上限判定（FR-012 実装時） |
| `app.models` | SQLAlchemy モデル。現時点は users、sources、subtitle_cues、vocabulary_items。FR-011 / FR-012 の cache / usage はそれぞれの実装時に追加する |
| `app.schemas` | リクエスト / レスポンスの Pydantic スキーマ。現時点は sources の仮作成・一覧・取り込み・取得、辞書の応答、単語帳の保存・一覧・削除 |
| `app.database` | DB セッションと接続 |
| `app.config` | 環境変数から設定を読み込む |

外部ライブラリや辞書APIの差し替えは、サービス層の内側に閉じ、API の入出力は変更しない。

### 4.2 フロントエンド

| モジュール | 責務 |
|------------|------|
| `app/page` | トップ画面。見出しと `SourceImportPanel` を置く |
| `components/SourceImportPanel` | トップ画面の状態（取り込み中か、結果のメッセージ、一覧）を持ち、下の3つをつなぐ。取り込みは同時に1つだけにする |
| `components/YoutubeImportForm` | YouTube の URL（または動画 ID）の入力と送信。カードの見た目（issue #61） |
| `components/SubtitleFileImportForm` | 字幕ファイル（.srt / .vtt）の選択と送信。点線の枠へのドロップと、選んだその場での形式・大きさの確認（issue #61） |
| `components/SourceList` | 取り込んだソースの一覧（種類、タイトル、日時）。直前に取り込んだものを強調する |
| `app/study/[sourceId]/page` | 学習画面。URL の `sourceId` を `StudyView` に渡す |
| `components/StudyView` | 学習画面の状態（字幕の読み込み、再生位置、今の行、調べている単語）を持ち、プレイヤー・字幕一覧・単語ポップアップをつなぐ。ファイルの字幕ではプレイヤーを出さない |
| `app/layout` | 全画面共通の外枠。`VocabularyProvider`、`ProfileProvider` と `AppShell` を置く |
| `proxy.ts` | ログインしていなければ、どの画面もログイン画面（`/auth/sign-in`）へ移す（Next.js 16 の proxy。Neon Auth の `auth.middleware`）。`/api/auth`、`/auth/sign-in`、`/auth/sign-up` はログインなしで開ける。アプリのアイコン（`favicon.ico`、`icon.svg`、`apple-icon.png`）は確かめない（ログイン画面のタブにもアイコンを出すため。issue #62） |
| `app/api/auth/[...path]/route` | ログイン・登録・ログアウトの要求を Neon Auth へ中継する。ログインの Cookie はこの画面の住所に置く |
| `app/auth/sign-in/page`、`app/auth/sign-up/page` | ログイン画面と登録画面。`AuthForm` を置く。ログイン中に開いたら、トップへ移す（`redirectIfSignedIn`。戻るボタンでブラウザが前の画面を出したときは読み直して同じ確認をする）。Cookie を読むので `dynamic = "force-dynamic"` にする（ビルドで前もって作らない） |
| `components/AuthForm` | メールアドレスとパスワードで、ログイン・登録する。登録の名前はメールアドレスの `@` より前を使う。Neon Auth は登録と同時にログインさせるが、登録のあとはいったんログアウトし、ログイン画面に「登録しました」と出してログインしてもらう（オーナーの判断、2026-11-23） |
| `lib/auth/server`、`lib/auth/client` | Neon Auth のサーバー側とブラウザ側の設定。`getAccessToken` が API に渡す JWT を返す |
| `app/vocabulary/page` | 単語帳画面。`VocabularyList` を置く |
| `app/profile/page`、`components/ProfileView` | プロフィール画面。表示名の欄（「名前を変える」で入力欄に変わる）と、学習の記録（4 つの数、単語帳の中身の帯、週ごとの棒グラフと折れ線グラフ）（issue #76） |
| `components/ProfileProvider` | 表示名とアイコンを画面をまたいで 1 か所で持つ。プロフィール画面で保存したら、メニューの名前と丸もすぐに変わる（issue #76、#80） |
| `components/Avatar` | プロフィールのアイコン。動物の絵（SVG、アプリに同梱）に小物を別の層で重ねる。メガネは動物ごとの目の位置に合わせる。動物を選んでいなければ頭文字の丸、名前も無ければ人の形（issue #80） |
| `components/AvatarDialog` | アイコンを選ぶ小さな窓。上に組み合わせの見本、「動物」「小物」のタブ、まだ使えない小物は薄く鍵と条件を出して押せない。「これにする」で保存し、「やめる」「×」・Esc では変えない。開いている間は、Tab で窓の外へ移らないようにする（issue #80） |
| `lib/avatar` | 選べる動物と小物の名前と呼び方、条件の短い文（issue #80） |
| `lib/profile` | 表示名の確かめ（バックエンドと同じ決まりと文言）、頭文字、日付の短い形（issue #76） |
| `components/AppShell` | 全画面の骨組み。左のメニュー（トップ・単語帳・復習、保存済みの単語数、アイコン・表示名・メールアドレスのプロフィールへの入口とログアウト、開け閉めと状態の記憶）と、右の中身。ログインしていない間は、マークとアプリ名だけのヘッダー（issue #48、#62、#76） |
| `components/AppMark` | アプリのマーク（ヘッドホンをしたクマ）。ヘッダーとメニューに出す。`app/icon.svg` と同じ絵で、ずれないことをテストで確かめる（issue #62） |
| `components/VocabularyProvider` | 単語帳の一覧を画面をまたいで 1 か所で持ち、保存・削除のあとに取り直す。メニューの件数、学習画面の「保存済み」、単語帳画面、復習画面が同じ一覧を見る |
| `components/VocabularyList` | 単語帳の一覧、出典の学習画面を開く、削除 |
| `components/EmptyState` | 単語帳と復習が空のときの案内。次にやる手順と、トップへ進むボタンを出す（issue #59） |
| `app/review/page`、`components/ReviewView` | 復習画面。カードをめくり、「覚えた / まだ」を記録して次へ進む（FR-006） |
| `lib/review` | 復習で出すカードの並べ方（`buildDeck`）と、セリフの中の単語を目立たせるための分け方（`splitSentence`） |
| `components/YoutubePlayer` | YouTube IFrame Player のラップ。再生位置の通知とシーク |
| `components/CueList` | 字幕一覧、現在行のハイライトと追従、行クリック。単語を 1 語ずつ分けて表示する |
| `components/WordPopup` | 意味・品詞・発音の表示と、単語帳への保存 |
| `components/GrammarPanel` | セリフの文法解説の表示（FR-011 実装時） |
| `components/AiUsageCounter` | AI 使用回数と上限の表示（FR-012 実装時） |
| `lib/api` | バックエンド API クライアント。現時点は sources の一覧と詳細（字幕つき）、YouTube とファイルの取り込み、辞書、単語帳の保存・一覧・削除。エラーは `code` と `status` を持つ `ApiError` にそろえる |
| `lib/importMessages` | 取り込みのエラーを画面に出す日本語にする。送る前のファイルの確認（形式と 2MB） |
| `lib/cues` | 再生位置から今の行を探す、時刻の表示、本文を単語とそれ以外に分ける |
| `lib/dictionary` | 品詞の日本語、単語帳に残す意味の文字列を作る、押した語を保存の形にする |
| `lib/aiLines` | 字幕の行ごとに AI で作るもの（カタカナ、日本語訳）を画面から頼む仕組み。オン・オフの記憶（`useStoredSwitch`）と、保存済みを読んで残りを今の行から 20 行ずつ頼む流れ（`useAiLines`） |
| `lib/katakana` | 字幕の本文を、読みの付く部分と付かない部分に切り分ける |

---

## 5. フロントエンド設計

### 5.1 画面構成

画面は3つとする。MVP の導線は「トップ → 学習画面 → 単語ポップアップ / 単語帳」である。見た目の方針は 5.5 に従う。

#### 全画面の骨組み（左のメニュー、issue #48）

横の空白が多い点と、ヘッダーのメニューがわかりづらい点を直すため、オーナーがモックで選んだ形（左のメニューと広い中身）にする。

- ログインしていれば、左にメニュー、右に各画面の中身を置く。ログイン・登録の画面と、ログインしていない間は、マークとアプリ名だけのヘッダーにする
- **開いた状態（幅 272px）**: 上にマーク（クマ、5.5「アプリのアイコン」）とアプリ名と、その右に控えめな「畳む」アイコン（枠や影なし、灰色）。メニューは「トップ（字幕を取り込む）」「単語帳（保存した単語）」「復習（カードで覚える）」をアイコン付きで並べ、今いる画面を青く塗る（`aria-current="page"`）。単語帳には件数のバッジ。下に、アイコン（選んだ動物と小物。選んでいなければ頭文字の丸。issue #80）と表示名とメールアドレス（押すとプロフィールを開く。右に「›」。issue #76）とログアウト。表示名がまだ無ければ、人の形の印と「名前を決める」を出す
- **畳んだ状態（幅 76px）**: アイコンと短い名前だけ。下のプロフィールへの入口は頭文字の丸だけにする。左上はアプリのマーク（クマ。地の色は付けない。issue #62 で緑の地の「英」から変えた）で、マウスを乗せる（キーボードで移る）と同じ場所が「開く」アイコンに変わり、押すと開く（マークと開くボタンを縦に並べないのはオーナーの判断）
- 開け閉めはブラウザ（`localStorage`）に覚えさせる。学習画面とほかの画面で分けて覚え、何も覚えていなければ学習画面だけ畳む（学習画面は動画と字幕を広く使うため）。読めないときは既定の状態で動く。サーバーで作る最初の画面と食い違わないよう、覚えた状態は画面を出したあとに読む
- メニューは画面の高さに合わせて固定し、本文だけがスクロールする
- 幅 720px 以下では、メニューを上に置き、1 段目にアプリ名とプロフィールの丸とログアウト、2 段目にメニューの 3 項目を横に並べる。畳むボタンは出さない
- 背景は薄い灰色（#f7f7f7）にし、カードを白く浮かせる。中身の幅は最大 1080px（学習画面は 1280px）
- 各画面の中身は、メニューの有り無しにかかわらず、同じ入れ物の同じ位置に置く。入れ替えるのは、上のヘッダーと左のメニューだけにする（issue #72）。ログインの確認（Neon Auth）は画面を出したあとに終わるので、置き場所が変わると React が中身を作り直し、確認が終わる前に取り込んだときの結果の帯や「学習を始める」、入力途中の値が消えていた。メニューが無いときの入れ物（`.app-plain`）は `display: contents` にして、箱を作らず、これまでどおりヘッダーの下に中身が並んで見えるようにする

#### トップ画面（`/`）

トップ画面では、YouTube の URL かファイルから英語字幕を取り込む（FR-001 / FR-002）。下のワイヤーフレームのうち、ヘッダーの連続学習日数と XP は、その機能を作るときに足す（現時点では出さない）。

全画面共通のメニューは、画面の左に置く（`AppShell`、issue #48。下の「全画面の骨組み」）。そこに保存済みの単語数を出す。件数は単語帳の一覧（`GET /api/vocabulary`）の長さで、保存・削除のたびに取り直す。読み込み中は 0 ではなく「…」を出す。一覧を取れなかったときも 0 ではなく「!」を出し、理由を `title` と読み上げで伝える（保存してあるのに 0 と出ると、消えたと勘違いされるため）

```
┌─────────────────────────────────────────────┐
│ Header   英語字幕学習アプリ  🔥3日  XP  [単語帳] │
├─────────────────────────────────────────────┤
│ ▶ YouTube の動画から  │ ▤ 字幕ファイルから     │
│ [ YouTube の URL を貼る ] │ ┌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌┐ │
│                       │ ╎ここにファイルをドロップ╎ │
│                       │ ╎  [ファイルを選ぶ]   ╎ │
│                       │ └╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌┘ │
│ [字幕を取り込む]        │ [ファイルを取り込む]    │
│                                             │
│ （エラー時はここに理由を表示する）              │
└─────────────────────────────────────────────┘
```

- 「YouTube の動画から」と「字幕ファイルから」の 2 枚のカードは、広い画面では横に 2 つ並べ（1 つ 340px 以上）、狭い画面では縦に積む。その下に「取り込んだ字幕」（issue #48）
- 2 枚のカードは、見出しを 1 段にし、左に小さな印を置く（YouTube は赤い YouTube のマーク、ファイルは青い線のファイルの絵。どちらも地の色は付けない）。2 枚の高さをそろえ、取り込むボタンをカードの下にそろえる。見出しの下のラベルと、カードの下の説明文は出さない（issue #61。見せ方はオーナーがモックで決めた）
- YouTube の入力欄は、例の文「YouTube の URL を貼る」を出す。ラベル「YouTube の URL」は画面に出さず、読み上げにだけ渡す。11 文字の動画 ID だけを貼っても、これまでどおり取り込める（画面に書かないだけ）
- 字幕ファイルは、ブラウザ標準のファイル選択を見えなくし、点線の枠にする。枠の中に「ここにファイルをドロップ」、「ファイルを選ぶ」ボタン、小さく「.srt / .vtt、UTF-8、2MB まで」を出す。枠へのドラッグ＆ドロップでも、ボタンでも、枠のほかの所を押しても選べる。ドラッグ中は枠を青くし、「ここで離すと選べます」にする。キーボードでは「ファイルを選ぶ」「選び直す」のボタンから選ぶ（見えない input には Tab で移らない）
- 選んだあとは、枠の中にファイル名と大きさ（「47 KB」「2.6 MB」）と「選び直す」を出し、枠を緑にする。形式（.srt / .vtt）や大きさ（2MB）が違うときは、選んだ（ドロップした）その場で枠を赤くし、枠の中に理由を出し、「ファイルを取り込む」は押せないままにする。文は取り込むときの確認と同じ。取り込みに成功したら、最初の状態に戻す。失敗したら、選んだファイルを残す
- YouTube は `POST /api/sources/youtube`、ファイルは `POST /api/sources/files` を呼ぶ
- 取り込み中は、両方のボタンと入力を押せなくし、押したボタンの文字を「取り込み中…」にする
- 成功したら「○件の字幕を保存しました（タイトル）。」と出し、`GET /api/sources` で一覧を取り直す。直前に取り込んだものは一覧で強調する。メッセージに「学習を始める」のリンクを付け、一覧のタイトルからも学習画面へ移れるようにする（自動では移らない。結果のメッセージを読めるようにするため）
- 失敗したら、API の `error.message`（原因ごとの日本語）を出す。字幕が取れない動画では、ファイル読み込みの案内を添える。サーバーに届かないとき、サーバー内部のエラーのときは、次にどうすればよいかがわかる文に置き換える
- ファイルは、送る前に拡張子（.srt / .vtt）と大きさ（2MB）を画面で確かめる（選んだとき・ドロップしたときと、取り込むときの両方）。大きなファイルを無駄に送らないため。最終的な確認はバックエンドが行う
- 仮のフォーム（表示名の保存）は画面から外した。仮の API（3.10）とそのテストは残す

#### 学習画面（`/study/[sourceId]`）

```
┌─────────────────────────────────────────────┐
│ Header  タイトル  🔥3日 XP  AI 3/1000 [トップ][単語帳] │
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
│  │ hello  ハロー  /həˈloʊ/              │    │
│  │ Used as a greeting...               │    │
│  │            [単語帳に保存]  [閉じる]   │    │
│  └─────────────────────────────────────┘    │
└─────────────────────────────────────────────┘
```

- 見出しに「← トップに戻る」を置く。学習画面ではメニューを畳んで使うことが多いため（issue #48）
- 画面を開くと `GET /api/sources/{id}` で字幕を読み込む。見つからない ID（404）や UUID でない ID（400）では、見つからない旨とトップへのリンクを出す
- `source_type=file` かつ `youtube_video_id` がない場合は、左側のプレイヤーを出さず、字幕一覧のみを表示する。行は押せない
- 幅が 900px 以上では動画（左）と字幕一覧（右）を横に並べ、それより狭い画面では縦に積む。字幕一覧は枠の中でスクロールする
- 動画が埋め込みでの再生を許可していないときなどは、プレイヤーの下に理由を出す。字幕一覧はそのまま読める
- 字幕の本文の単語は、1 語ずつ押せるボタンにする（5.4）。押すと `GET /api/dictionary` で意味を引き、画面の下にポップアップを出す。単語を押しても、行の移動（シーク）はしない。動画も止めない
- ポップアップは画面を覆わない下寄せの小窓にし、動画と字幕を見たまま読めるようにする。見出しの語、発音記号、日本語の意味（最大 5 件）、出てきたセリフを出す。日本語の意味があるときは、英英の語釈は出さない（issue #34）
- 変化形を元の形で引いたときは、日本語の意味の上に「**fail** の過去形・過去分詞」を出す。元の形を太字にし、辞書で引く形を覚えられるようにする（issue #43）
- 英和辞書に無い語は、「日本語の意味は見つかりませんでした。英語の説明を出しています。」と添えて、品詞ごとの英英の語釈（最大 3 件）を出す。品詞はよく出るもの（名詞・動詞など）に日本語を添える
- 調べている間は「意味を調べています…」、見つからない・辞書につながらないときは API の `message` を赤い帯で出す。学習画面はそのまま使える
- 続けて別の単語を押したときは、最後に押した単語の結果だけを出す（先に押した単語の結果が後から届いても捨てる）
- 「閉じる」か Esc で閉じ、押した単語にフォーカスを戻す。開いたときは「閉じる」にフォーカスを移す
- 「単語帳に保存」で、単語・意味・発音・出てきたセリフ・出典（ソースと字幕行）を `POST /api/vocabulary` で保存する。保存する単語は、辞書で引けた見出し（`nobody's` を `nobody` で引き直したときは `nobody`）。意味は、ポップアップに出した日本語の意味を 1 件 1 行で保存する（変化形のときは「fail の過去形・過去分詞」を 1 行目に置く）。日本語の意味が無い語は、英英の語釈を品詞ごとに 1 行で保存する。辞書に無い単語や辞書の障害のときは、意味なしで保存する。すでに保存した単語の意味は書き換えない
- 意味を調べている間は、保存ボタンを押せない。同じ字幕行の同じ単語がもう単語帳にあるときは、ボタンを「保存済み」にして押せなくする。保存したら「単語帳に保存しました。」、すでにあったら「この単語は、このセリフでもう保存してあります。」と出す
- 単語帳の「開く」から来たときは、URL に `?cue={字幕行の id}` が付く。その行を青の破線で囲み、字幕一覧をその行までスクロールする（再生中の行の緑とは別に見せる）。再生中の行と同じになったときは、緑の背景に青の破線を重ねて、両方がわかるようにする
- ヘッダーの連続学習日数と XP は、画面をまたいで表示する。AI 使用回数（例: `AI 3/1000`）は FR-012 実装後に出す
- 字幕の欄の右上に「カタカナ」のスイッチ（`role="switch"`）を置く。オン・オフはブラウザ（`localStorage` の `katakana-on`）に覚えさせ、オフのときは AI を呼ばない（issue #49）
- オンにすると、保存済みの読み（`GET /api/sources/{id}/katakana`）を読み、まだ無い行を、今の行（無ければ先頭）から後ろ、そのあと前の順に、20 行ずつ `POST` で頼む。作れた行から順に出す
- 読みは、まとまりごとに英文の上に小さく振る。まとまりの中の単語も、これまでどおり押すと意味が出る。オンのときは行の間を広げ、読みのある行もない行も同じ高さにする
- `<ruby>` は使わない（issue #57）。`<ruby>` は読みが英語より長いと英語のほうを押し広げ、字の間隔や行の高さが崩れるため。英文は読みが無いときと同じ並びのまま出し、読みは英文に重ねた別の層（`KanaText`）に置く。描いたあとに、各まとまりが画面のどの行のどこにあるかを測り、その真上に置く。欄の幅が変わったら（`ResizeObserver`）置き直す
- 読みは英語の真ん中に置くのを基本にする。読みが英語より長く隣と重なるときは左右にずらし、行に入りきらないときだけ、その行の読みを横に詰める（`lib/katakana.ts` の `placeKanaLabels`）。読みは欄からはみ出さない
- まとまりが行の途中で折り返したときは、読みの区切り（空白）の数が英語の語の数と同じなら、読みも語ごとに分けてそれぞれの行の上に出す。合わないときは、読みを全部最初の行に出す（`splitKanaByLines`）。2 行目以降も「読み・英文・読み・英文」の順に並ぶ
- 英文にマウスを置くと、そのまとまりに点線の下線を引き、読みの色を濃くして、どの読みがどの英語のものかを分かるようにする
- 作っている途中の行は「読みを作っています…」、作れなかった行（`failed`）は「この行の読みは作れませんでした」と小さく出す
- オンのときは、スイッチの下の右端に、今日の AI の使用回数を `AI 12/800` のように小さく出す（`AiUsageCounter`、issue #68）。上限の 8 割以上（800 回なら 640 回から）で琥珀色、上限に達したら赤にする。読み上げでは「今日の AI 使用: 12 / 800 回」と読む
- 「AI が作った目安です」の注意書きと、「行を押すと再生」などの操作説明は出さない。字幕を読むことに集中できるようにするため（issue #68、オーナーの判断）
- 1 分の上限（`AI_RATE_LIMITED`）なら 15 秒待って頼み直す。待っている間は、エラーの赤い帯は出さない。頼んでいる行のうち最初の行に、「作っています…」の代わりに「AI が混み合っているので、少し待っています…」と小さく出す（`role="status"`）。カタカナと日本語訳の両方が待っていても、出すのはこの 1 つだけ（issue #68）
- 今日の上限・つながらないときは、理由を赤い帯（`role="alert"`）で出して止める。字幕・意味・単語帳はそのまま使える
- 「カタカナ」の隣に「日本語訳」のスイッチを置く（issue #52）。最初はオフで、オン・オフは `localStorage` の `translation-on` に覚えさせる。頼み方（保存済みを読み、残りを今の行から 20 行ずつ）、待ち方、止め方はカタカナと同じ
- 訳は英文の下に、少し小さい灰色の字で出す。カタカナと両方オンのときは、上にカタカナ、真ん中に英文、下に訳になる。作っている途中の行は「訳を作っています…」、作れなかった行は「この行の訳は作れませんでした」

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

- 「開く」は出典の学習画面へ遷移し、可能なら該当行がわかる状態にする（`/study/{source_id}?cue={cue_id}`）。出典の字幕が削除されて `source_id` が NULL のときは、「開く」の代わりに「出典の字幕は削除されています」と出す
- 件数が 0 のときは、空の案内（`EmptyState`、issue #59）を出す。真ん中に、目印の絵、「単語帳はまだ空です」の見出し、短い説明、1・2・3 の手順（字幕を選ぶ → 単語を押す → 保存する）、トップへ進む緑のボタン（`button-primary` の見た目のリンク「トップで字幕を選ぶ」）を並べる。手順は広い幅では横に 3 つ、狭い幅では縦に並ぶ。見せ方はオーナーがモックで決めた（真ん中寄せ）。読み込み中と、一覧を取れなかったときは出さない
- 実装では、狭い画面でも読めるよう、表ではなく 1 語ずつのカードにする。単語、発音、保存日時、意味（品詞ごとに改行）、出てきたセリフ、「開く」「削除」を出す
- カードは 2 列以上に並べ（1 つ 340px 以上）、横幅と高さをそろえる。どの段も一番高いカードに合わせ、「開く」「削除」はカードの一番下にそろえる。1 列になる狭い画面では高さをそろえない（下が大きく空くため）。上に「単語帳（◯語）」と「覚えた ◯ 語・まだ ◯ 語」（まだは未回答を含む）を出す（issue #48、オーナーの判断）
- 復習で「覚えた」にした単語（`review_status` が `known`）は、単語の横に「覚えた」の印を出す。「まだ」と未回答には付けない（issue #45 でオーナーが決めた）
- 「削除」は確認のダイアログを出してから `DELETE /api/vocabulary/{id}` を呼ぶ。消した単語は戻せないため

#### 復習画面（`/review`、FR-006、issue #45）

```
┌─────────────────────────────────────────────┐
│ Header          トップ 単語帳 復習            │
├─────────────────────────────────────────────┤
│ 復習                                   2 / 5 │
│ ┌─────────────────────────────────────────┐ │
│ │               failed                    │ │
│ │       We [failed] too many times.       │ │
│ │ ─────────────────────────（めくったあと）│ │
│ │ /feɪld/                                  │ │
│ │ fail の過去形・過去分詞                   │ │
│ │ 失敗した,しくじる;落第した               │ │
│ └─────────────────────────────────────────┘ │
│            [まだ]      [覚えた]               │
└─────────────────────────────────────────────┘
```

- 単語帳の単語を 1 枚ずつカードで出す。表は単語と出てきたセリフ（その単語を目立たせる）、「めくる」かカードを押すと、裏の発音と意味（単語帳に保存した `definition`）を出す
- 裏を見たら「覚えた」「まだ」を押す。押すたびに `POST /api/vocabulary/{id}/review` で記録して次のカードへ進み、単語帳の一覧も取り直す（途中で単語帳の画面に移っても「覚えた」の印がそろう）。途中で閉じても、答えた分は残る
- 出す順: `review_status` が `known` でない単語（「まだ」と、まだ答えていない単語）をシャッフルする。全部 `known` なら全部をシャッフルし、そのことを一言出す。並べるのは開いたときに 1 回だけ（答えるたびに並べ直さない）
- 最後まで答えたら「◯ 枚中 ◯ 枚を覚えた」と「もう一度」「単語帳を見る」を出す。「もう一度」は単語帳を取り直してから並べ直す（今答えた「まだ」の単語だけが出る）
- 単語帳が空なら、単語帳画面と同じ空の案内（`EmptyState`）を、見出し「復習する単語がまだありません」と説明「単語帳に保存した単語が、ここでカードになります。」で出す（issue #59）。単語帳と復習で単語を集める手順は同じなので、部品を共通にし、見出しと説明だけを変える
- キーボード: スペース・Enter でめくる、← で「まだ」、→ で「覚えた」。リンクや入力欄にフォーカスがあるときは受け付けない
- めくった直後 0.4 秒は答えを受け付けず、その間は「まだ」「覚えた」を押せない見た目にする。「めくる」と「まだ」「覚えた」は別のボタンとして作る。「めくる」のダブルクリックやスペースの 2 度押しで、裏を読む前に答えが記録されないようにするため
- 間隔をあけて出し直す仕組み（間隔反復）は入れない（オーナーと決めた）
- カードは真ん中に置き、幅は 760px まで（横に広げすぎると読みにくいため）。単語は大きく（2.75rem）、上に進み具合の棒（答え終えた枚数の割合）と「◯ / ◯」を出す。「まだ」「覚えた」のボタンも大きめにする（issue #48）

#### プロフィール画面（`/profile`、FR-013、issue #76）

```
┌──────────┬──────────────────────────────────────────────┐
│ メニュー  │ プロフィール                                   │
│          │ ┌──────────────────────────────────────────┐ │
│          │ │ (山)  表示名                  [✎ 名前を変える]│ │
│          │ │       山田 太郎                             │ │
│          │ │       user@example.com                     │ │
│          │ └──────────────────────────────────────────┘ │
│          │ 学習の記録                                     │
│          │ [単語帳の単語 58] [復習した単語 42] [覚えた 30] [まだ 12] │
│          │ ┌ 単語帳の中身（58 語） ■覚えた ■まだ ■まだ答えていない ┐ │
│          │ │ ██████████████████░░░░░░░▒▒▒▒▒▒▒▒▒▒       │ │
│          │ └──────────────────────────────────────────┘ │
│ (山)山田 ›│ ┌ 週ごとに保存した単語 ┐ ┌ 単語帳の単語数の移り変わり ┐ │
│ ログアウト│ │  棒グラフ（8 週）    │ │  折れ線グラフ（8 週）      │ │
└──────────┴──────────────────────────────────────────────┘
```

- 見せ方は、オーナーがモックで決めた（名前を大きく見せ、記録は数とグラフで、統計のページのようにする）
- 表示名: 「名前を変える」（まだ無ければ「名前を決める」）を押すと、入力欄と「保存する」「やめる」に変わる。入力欄の下に「◯ / 20」を出し、20 を超えたら赤くする。送る前に空・長すぎる・制御文字を確かめ、だめなら送らずに理由を出す（文言はバックエンドと同じ）。保存したら「保存しました」を出し、メニューの名前も変える
- 4 つの数（単語帳の単語・復習した単語・覚えた・まだ）は、横 1 列か、狭いときは 2 枚ずつ 2 段に並べる（3 枚と 1 枚に分かれないように、中身の幅で切り替える）。0 のときも案内の文は足さない（オーナーの判断）
- 単語帳の中身の帯: 覚えた（緑 #3f9e00）・まだ（橙 #f59a00）・まだ答えていない（灰）の割合。上の「覚えた」「まだ」の数も同じ色にする。重く見えない明るさにした（どちらもオーナーの判断）。この明るさでは、色の見え方によって緑と橙が近く見えるので、帯の切れ目（2px）と、数を書いた凡例でも見分けられるようにする。凡例に数も書く。単語が 0 なら、灰色の帯に「単語を保存すると、ここに割合が出ます。」
- 週ごとのグラフ: 最近 8 週。横軸は週（月曜日の日付）、縦軸は語数で、一番上の目盛りに「語」を付ける。目盛りは 0 から 3 つに分けた、きりのよい数にする。棒や点にマウスを乗せると、その週の数を出す。読み上げ用に、同じ数を見えない表でも出す。グラフの下に操作や数え方の説明文は置かない（オーナーの判断）
- 0 件でも、数は 0、グラフは 0 の線で出し、形を崩さない
- アイコン（issue #80）: 名前のカードの丸は、選んだ動物と小物で出す。「アイコンを変える」で小さな窓を開く。窓は、上に今の組み合わせの見本（「ネコ・メガネ にする」）、「動物」と「小物」のタブ、一覧、「やめる」「これにする」。動物の一覧の最初は「頭文字」（名前が無ければ「なし」）で、選んでいない状態に戻せる。小物の一覧は、今選んでいる動物にかぶせて見せる。まだ使えない小物は薄くして押せないようにし、鍵の印と条件（「覚えた 50 語」など）を出す。タブを切り替えても窓の高さは変えない。アイコン選びはプロフィールの主役ではないので、画面に欄を広げず、窓で開く（オーナーがモックで選んだ）

### 5.2 画面と機能の対応

| 画面 | パス | 利用する機能 |
|------|------|----------------|
| トップ | `/` | FR-001, FR-002 |
| 学習画面 | `/study/[sourceId]` | FR-003, FR-004, FR-005（保存）、FR-007（字幕の日本語訳）、FR-010（字幕のカタカナ）、FR-012（AI の使用回数）。MVP 後は FR-011 |
| 単語帳 | `/vocabulary` | FR-005（一覧・削除・出典へ戻る） |
| 復習 | `/review` | FR-006（カードで復習し、「覚えた / まだ」を記録する） |
| プロフィール | `/profile` | FR-013（表示名、学習の記録） |

上表は目標の対応である。`/` の FR-001 と FR-002（URL 入力とファイル選択）、学習画面の FR-003（動画と字幕の同期）と FR-004（単語の意味）、FR-005（学習画面からの保存と単語帳画面）は実装済みである。ここまでで MVP（FR-001〜FR-005）がそろう。

### 5.3 プレイヤーと字幕の同期

- YouTube 公式の IFrame Player API を利用する
- API の script（`https://www.youtube.com/iframe_api`）は、ページの中で 1 回だけ読み込む
- プレイヤーの再生時刻（秒）を 250ms ごとに読み、ミリ秒に変換する。一時停止中のシークでも位置が変わるため、再生中に限らず読む
- `start_ms <= now < end_ms` の行を現在行とする。自動生成の字幕は前後の行の時間が重なることが多い（例: 153 行のうち 149 か所）。重なっているときは、後から始まった行を現在行とする。どの行にも入らない時刻（行と行の間）は、ハイライトを消す
- 現在行が変わったらハイライトを更新し、現在行が字幕一覧の枠の上から 3 分の 1 あたりに来るように、枠の中だけをスクロールする（ページ全体は動かさない）
- 行クリック時は、その `start_ms` へ `seekTo` して再生する。次の読み取りを待たずに、押した行をすぐハイライトする。キーボードでは、行の先頭の時刻のボタンで同じ操作ができる
- 動画ファイルのダウンロードや、非公式の動画ストリーム取得は行わない

### 5.4 単語の切り出し

- クリックされた語を対象とする（行全体ではない）
- 前後の句読点を除き、辞書引き用に正規化する（大文字小文字の差は辞書側またはサービス層で吸収する）
- 画面では、英字と数字の並びを 1 語とする。`I'm` や `don't` のように間にアポストロフィがあるものは 1 語にまとめる。空白や句読点は単語に含めない（`lib/cues` の `splitCueText`）
- 押せるのは英字だけの語（`lib/cues` の `isLookupWord`）。`2026` や `3D` のように数字を含む語は押せない。バックエンドの整形（3.5）と同じ形にそろえる
- 辞書で引く前の整形（小文字、前後の記号、`’`）はバックエンドが行う。画面は押した語をそのまま送る
- `I'm` や `you're` などの短縮形は、英英辞書には無いことが多いが、英和辞書には載っている（3.5）。どちらにも無ければ見つからない旨を出す。`'s` だけは外して引き直す（3.5）
- フレーズ選択は MVP の対象外とする（単一トークンを基本とする）

### 5.5 画面の見た目

画面の見た目は Duolingo を参考にする。白を基調とし、主なボタンは鮮やかな緑で、下にフチのついたやや厚みのある形とする。メニューは左に置く（5.1「全画面の骨組み」）。連続学習日数と XP ゲージを置くなら、メニューの中に置く（現時点では出さない）。公式のロゴ、キャラクター、商品名そのものは使わない（雰囲気だけを参考にする）。

#### アプリのアイコン（issue #62）

- 絵柄は、ヘッドホンをした茶色のクマの顔（ヘッドホンはアプリの緑 #58cc02）。オーナーがモックの候補から選んだ。鳥は、同じ緑を使う語学アプリのキャラクターに似るので候補から外した
- 元の絵は `frontend/src/app/icon.svg`（64×64 の SVG。円と角丸の四角と線だけで描き、字体に頼らない）。Next.js の決まりに沿って `app/` に置くと、タブのアイコンとして使われる
- `apple-icon.png`（180px、ホーム画面に追加したとき）と `favicon.ico`（16・32・48px、SVG を読めない古いブラウザ向け）は、`icon.svg` から `frontend/scripts/make-icons.mjs` で作る。ホーム画面用は、透明な所が黒く出る端末があるので白い地を敷き、端末が角を丸めて切ってもヘッドホンが欠けないよう周りを空ける。絵を変えたら、`frontend` で `node scripts/make-icons.mjs` を実行し直す（変換には Next.js が入れている sharp を使う）
- ヘッダーとメニューのマークは、同じ絵を React の部品（`components/AppMark`）で描く
- 出どころ: Claude（AI）がこのアプリのために SVG を手で書いた。素材、写真、ほかの人の絵は使っていない。有料のサービスも使っておらず、費用はかかっていない

---

## 6. セキュリティ設計

### 6.1 認証・認可

ログインは Neon Auth（Managed Better Auth。Free プランで 60,000 MAU まで、カード不要）に任せる（FR-009、TBD-002 は 2026-11-22 に「必要」と確定）。アプリはパスワードを持たない。

- **画面（Next.js）**: `@neon/auth` でログインする。ログインの Cookie は画面の住所（`/api/auth/[...path]`）に置く。ログインしていなければ、`proxy.ts` がどの画面もログイン画面へ移す。ログイン方法はメールアドレスとパスワード
- **画面から API へ**: 画面と API は住所が違うので、Cookie ではなく JWT を `Authorization: Bearer <JWT>` で渡す。JWT は画面のサーバーの `/api/auth/token` を `fetch` で直接呼んで取る（同じ住所なのでログインの Cookie が付く）。`authClient.getSession()` の `data.session.token` は、Cookie のキャッシュから返るときは JWT ではなくセッション ID になるので使わない。`authClient.token()` も、SDK が `/token` をセッションの取得とみなし、キャッシュがあると JWT の無いセッション情報を返すので使わない（どちらも手元の検証で確認、`@neon/auth` 0.8.2）。期限は 15 分で、画面は期限の 1 分前まで手元の JWT を使い回し、それより近ければ取り直す。API が 401 を返したら、JWT を取り直して 1 回だけ送り直し、それでも 401 ならログイン画面へ移す
- **API（FastAPI）**: `app.api.deps.current_user`（Depends）が JWT を確かめる
  - 公開鍵は `<NEON_AUTH_BASE_URL>/.well-known/jwks.json`。プロセスの中で 1 時間キャッシュし、知らない `kid` が来たら取り直す。取りに行く待ち時間は 5 秒
  - アルゴリズムは EdDSA（Ed25519）だけを受け付ける
  - `iss` と `aud` は Auth URL の origin（パスを除いた部分。例: `https://ep-xxx.neonauth.us-east-1.aws.neon.tech`）。`exp`・`iss`・`aud`・`sub` は必須
  - 通行証が無い・`Bearer` 以外の書き方・形が違う・改ざん・別の鍵の署名・期限切れ・発行元違い・公開鍵を取れない、はすべて `UNAUTHORIZED`（401）。理由は利用者に見せず、ログ（WARNING）にだけ残す
  - 初めて正当な JWT が来たとき、`sub` をキーに `users` へ行を作る。同時に 2 つ届いても、一意制約とセーブポイントで 1 行にする
- **他人のデータ**: ソースと単語帳は `user_id` で本人の分だけにする。他人の ID は 404（3 章）
- **開発用のログイン省略は置かない**（2026-11-23 にオーナーが決定）。手元でも本物の Neon Auth でログインする（`localhost` は Neon Auth が最初から許可している）。pytest はテスト用の Ed25519 の鍵で JWT を作る（16.4）
- **起動の拒否**: `APP_ENV` が `stg` / `prod` なのに `NEON_AUTH_BASE_URL` が無いと、設定の読み込みで止まり、API は起動しない。誰もログインできないまま公開しないため
- **Neon 側の設定（オーナー / Edgar が行う）**: Auth の有効化、Trusted domain（stg は `https://pbl-individual-stg.vercel.app`）、メールとパスワードでのログイン。メール確認は今は無し（Neon の初期設定）。設定と環境変数の値はリポジトリに書かない
- stg の入り口の合言葉は、この節の対象外（別の層。必要なら別 issue）

### 6.2 入力バリデーション

- YouTube URL / 動画ID: 形式チェック。想定外の文字列は受け付けない
- 字幕ファイル: 拡張子および内容が `.srt` / `.vtt` であること。最大 2MB
- 単語: 最大長 200 文字。空文字は不可
- 表示名: 前後の空白を除いて 1〜20 文字。制御文字は不可（FR-013）
- アイコン: 用意した動物・小物の名前だけ。小物は条件に届いたものだけ（FR-013、issue #80）
- パスパラメータの UUID 形式チェック

### 6.3 CORS設定

- 許可オリジンはフロントエンドの URL のみとする（ローカルでは `http://localhost:3000`）
- 許可メソッド: `GET`, `POST`, `PUT`, `DELETE`, `OPTIONS`（`PUT` は表示名の保存で使う。issue #76）
- 許可ヘッダー: `Authorization`, `Content-Type`
- API へは Cookie を送らず、JWT を `Authorization` ヘッダーで渡すので、`allow_credentials` は付けない（FR-009）

### 6.3.1 外部に送るデータ（issue #49）

- カタカナの読みを作るため、字幕の英文を Groq に送る。オーナーが了承した（2026-11-23）
- 日本語訳（issue #52）も同じく、字幕の英文（頼む行と、その前後 2 行）を Groq に送る
- 送るのは字幕の本文だけで、利用者のメールアドレスや ID は送らない
- Groq の API キーは環境変数にだけ置き、ログや会話に出さない
- YouTube に断られたときは、動画の URL を Supadata に送る（issue #54）。送るのは動画の URL だけで、利用者の情報は送らない。Supadata のキーも環境変数にだけ置き、ログや会話に出さない

### 6.4 環境変数管理

- `.env` で管理し、`.gitignore` に `.env` を含める
- リポジトリには `.env.example` のみを置く
- stg と本番の秘密情報は、それぞれの Vercel と Render の環境変数に置く。stg と本番で、DB・Neon Auth・API キーの値を分ける
- Neon Auth の値（`NEON_AUTH_BASE_URL`、`NEON_AUTH_COOKIE_SECRET`）は、手元では `.env`、stg / 本番では Vercel と Render の環境変数に置く。`NEON_AUTH_COOKIE_SECRET` は秘密なので、会話やリポジトリに書かない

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
| UNAUTHORIZED | ログインしていない、または通行証（JWT）が正しくない（6.1）。message は「ログインしてください。」 | 401 |
| UNSUPPORTED_SUBTITLE_FORMAT | 対応していない字幕形式 | 400 |
| FILE_TOO_LARGE | アップロードサイズが上限を超えている | 413 |
| NOT_FOUND | リソースが見つからない | 404 |
| WORD_NOT_FOUND | 単語の語釈が見つからない | 404 |
| YOUTUBE_TRANSCRIPT_UNAVAILABLE | YouTube 字幕を取得できない | 422 |
| AI_QUOTA_EXCEEDED | 今日の AI の使用回数が上限（`GROQ_DAILY_REQUEST_LIMIT`）に達した | 429 |
| AI_RATE_LIMITED | AI（Groq）の 1 分あたりの上限に当たった。少し待てば使える | 429 |
| EXTERNAL_API_ERROR | 外部API（辞書や AI など）の障害 | 502 |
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
[2026-11-21 13:00:00] [INFO] [youtube_transcript] transcript fetched: video_id=xxxxxxxxxxx via=youtube language=en generated=True raw_cue_count=153 cue_count=110
[2026-11-21 13:00:05] [WARNING] [youtube_transcript] transcript unavailable: video_id=yyyyyyyyyyy reason=VideoUnavailable
[2026-11-24 13:00:00] [WARNING] [youtube_transcript] transcript blocked: video_id=xxxxxxxxxxx reason=RequestBlocked
[2026-11-24 13:00:05] [INFO] [youtube_transcript] transcript fetched: video_id=xxxxxxxxxxx via=supadata language=en raw_cue_count=153 cue_count=110
[2026-11-21 13:01:12] [ERROR] [subtitle_parser] failed to parse file: reason=invalid_timestamp
```

---

## 9. パフォーマンス設計

### 9.1 レスポンスタイム目標

- ヘルスチェック、単語帳一覧、ソース取得（すでに保存済み）: 1秒以内
- 字幕ファイルの解析（2MB 以下）: 数秒以内（2MB・約 2.4 万行の .srt で約 1.8 秒を確認）
- YouTube 字幕取得: 外部ライブラリの応答に依存する。バックエンドはタイムアウトを設ける（YouTube への 1 回の通信ごとに 30 秒。タイトルを取る oEmbed は 5 秒）
- Supadata での字幕取得（stg / 本番）: 1 回の通信ごとに 30 秒、202 で待つときは合わせて 60 秒まで。7 分の動画で 5 秒ほど（2026-11-24 の実測）
- 辞書API: 外部APIの応答に依存する。バックエンドはタイムアウトを設ける（目安: 5秒）
- カタカナの読み: AI に 20 行ずつ頼むので 1 回 3〜5 秒かかる（2026-11-23 の実測）。保存済みの行はすぐ出る。Groq の 1 分の上限（8,000 トークン）のため、長い動画は全部そろうまで 1〜2 分かかる
- 日本語訳: カタカナと同じく、20 行ずつ 1 回 3 秒ほど（2026-11-23 の実測）。カタカナと両方オンにすると、1 分の上限を 2 つで分け合うので、長い動画はそろうまでもう少しかかる
- 文法解説（キャッシュヒット）: 1秒以内
- 文法解説（新規生成）: 外部 AI API の応答に依存する。バックエンドはタイムアウトを設ける（目安: 30秒）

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
| 言語 | Python 3.12 | 3.11 以上。イメージは `python:3.12-slim` |
| Web フレームワーク | FastAPI 0.165 | 課題指定 |
| ASGI サーバ | Uvicorn 0.54 | 開発時は `--reload` |
| ORM | SQLAlchemy 2.1 | 接続ドライバは psycopg 3.3。マイグレーションは Alembic 1.20（1.20.1）。最初のリビジョンで `sources` を作る |
| データベース | PostgreSQL 16 | Compose で起動。イメージは `postgres:16` |
| テスト | pytest 9.2、httpx 0.28 | 開発用の依存として `requirements-dev.txt` に置く。API は FastAPI の TestClient で呼ぶ（16 章） |
| 字幕取得 | youtube-transcript-api 1.2.5 | 非公式。差し替え可能なサービス層（`app.services.youtube_transcript`）に閉じる。通信は requests 2.34。タイトルは oEmbed（標準ライブラリの urllib） |
| 字幕取得（断られたとき） | Supadata | 外部サービス。無料プラン（月 100 回、カード不要。2026-11-24 時点）。YouTube に断られたときだけ使う（issue #54）。requests で呼び、`app.services.supadata` に閉じる |
| 字幕解析 | 自前パーサ（`app.services.subtitle_parser`） | `.srt` / `.vtt`。アップロードの受け取りに python-multipart 0.0.34 |
| 辞書参照 | Free Dictionary API | 無料、登録不要。バックエンドから requests で呼び出す（タイムアウト 5 秒）。`app.services.dictionary` に閉じる。発音記号と英語の語釈に使う |
| 英和辞書 | EJDict（コミット `2dd9e71`） | パブリックドメイン（CC0）。`backend/app/data/ejdict.tsv.gz` に同梱し、ネットワークを使わない。取得元と作り直し方は `backend/app/data/README.md`。`app.services.ejdict` に閉じる |
| カタカナの読み、日本語訳 | Groq（`openai/gpt-oss-120b`） | 無料枠（カード不要。1 日 1,000 回・20 万トークン、1 分 30 回・8,000 トークン。2026-11-23 時点）。字幕の英文を Groq に送ることはオーナーが了承した。FR-010 / FR-012、issue #49。日本語訳（FR-007、issue #52）も同じモデルで、1 日の回数を共通に数える |
| 文法解説 | Groq API（第一候補） | 無料枠。モデル例: `gpt-oss-120b`。日次上限の目安は 1,000 リクエスト。FR-011 実装時 |

### 10.2 フロントエンド

| コンポーネント | 技術 | 備考 |
|----------------|------|------|
| フレームワーク | Next.js 16（App Router） | 課題指定。16.4 |
| 言語 | TypeScript 5.9 | 課題指定。UI は React 19 |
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
| DICTIONARY_API_BASE_URL | 辞書APIのベース URL（任意）。空なら Free Dictionary API の既定の URL を使う | （空） または https://api.dictionaryapi.dev/api/v2/entries/en |
| GROQ_API_KEY | Groq API キー（issue #49）。空なら AI を使う機能だけが止まる | （実値は `.env` のみ。`.env.example` には空またはダミー） |
| GROQ_MODEL | AI のモデル名（Groq では「提供元/名前」の形） | openai/gpt-oss-120b |
| GROQ_DAILY_REQUEST_LIMIT | 1 日あたりの AI リクエスト上限（Groq の無料枠より少し低く） | 800 |
| SUPADATA_API_KEY | Supadata の API キー（issue #54）。YouTube に断られたときだけ使う。空なら頼まない。手元では無くてもよい | （実値は `.env` と Render のみ） |
| LOG_LEVEL | ログレベル | INFO |
| APP_ENV | 動いている環境。`local` / `test` / `stg` / `prod`。`stg` / `prod` では `NEON_AUTH_BASE_URL` が無いと API が起動しない | local |
| NEON_AUTH_BASE_URL | Neon Auth の Auth URL。画面（ログイン）と API（JWT の確認）の両方で使う | https://ep-xxxx.neonauth.us-east-1.aws.neon.tech/neondb/auth |
| NEON_AUTH_COOKIE_SECRET | 画面がログインの Cookie に署名する秘密。32 文字以上。画面だけで使う | （実値は `.env` と Vercel のみ。`openssl rand -base64 32` で作る） |

### 11.2 設定ファイル

- `docker-compose.yml`: 3サービスの定義、ポート、ボリューム、環境変数
- `frontend/Dockerfile`, `backend/Dockerfile`: 各サービスのイメージ。`backend/Dockerfile` は開発用のイメージとして `requirements-dev.txt`（本番用の `requirements.txt` とテスト用の依存）を入れる
- `backend/requirements.txt`: アプリの実行に必要な依存。`backend/requirements-dev.txt`: それに加えてテスト用の依存（pytest、httpx）
- `backend/pytest.ini`: pytest の設定（`tests/` を対象にする）
- `.env.example`: 上記変数のひな形
- `.env`: ローカルの実値（コミットしない）

---

## 12. ディレクトリ構造

リポジトリルート（ローカルでは `PBL-individual-2026-11-21` を想定）の構成案を示す。

```
PBL-individual/
├── .github/
│   └── workflows/
│       ├── ci.yml        # PR で pytest・型チェック・ビルドを走らせる（issue #41）
│       └── e2e.yml       # stg を相手に E2E を 1 本走らせる（issue #40）
├── e2e/                  # Playwright の E2E（issue #40）。frontend とは別に依存を持つ
│   ├── package.json
│   ├── playwright.config.ts
│   ├── fixtures/
│   │   └── e2e-sample.srt    # 自分で書いた短い英文の字幕
│   └── tests/
│       └── study-flow.spec.ts
├── docker-compose.yml
├── .env.example
├── .gitignore
├── README.md
├── docs/
│   ├── requirements.md
│   ├── design.md
│   ├── workflow-rules.md
│   └── verification-log.md
├── frontend/
│   ├── Dockerfile
│   ├── package.json
│   ├── tsconfig.json
│   ├── vitest.config.mts
│   ├── scripts/
│   │   └── make-icons.mjs    # icon.svg から PNG と ICO を作る（issue #62）
│   └── src/
│       ├── app/
│       │   ├── page.tsx
│       │   ├── layout.tsx
│       │   ├── icon.svg          # アプリのアイコンの元の絵（issue #62）
│       │   ├── apple-icon.png    # ホーム画面用（icon.svg から作る）
│       │   ├── favicon.ico       # 古いブラウザ用（icon.svg から作る）
│       │   ├── api/auth/[...path]/route.ts
│       │   ├── auth/
│       │   │   ├── sign-in/page.tsx
│       │   │   └── sign-up/page.tsx
│       │   ├── study/
│       │   │   └── [sourceId]/
│       │   │       └── page.tsx
│       │   ├── vocabulary/
│       │   │   └── page.tsx
│       │   ├── review/
│       │   │   └── page.tsx
│       │   └── profile/
│       │       └── page.tsx     # プロフィール（issue #76）
│       ├── proxy.ts
│       ├── components/
│       │   ├── AppShell.tsx
│       │   ├── AppShell.test.tsx
│       │   ├── AppMark.tsx
│       │   ├── AppMark.test.tsx
│       │   ├── AuthForm.tsx
│       │   ├── VocabularyProvider.tsx
│       │   ├── ProfileProvider.tsx
│       │   ├── Avatar.tsx
│       │   ├── Avatar.test.tsx
│       │   ├── AvatarDialog.tsx
│       │   ├── ProfileView.tsx
│       │   ├── ProfileView.test.tsx
│       │   ├── VocabularyList.tsx
│       │   ├── EmptyState.tsx
│       │   ├── EmptyState.test.tsx
│       │   ├── ReviewView.tsx
│       │   ├── SourceImportPanel.tsx
│       │   ├── YoutubeImportForm.tsx
│       │   ├── SubtitleFileImportForm.tsx
│       │   ├── ImportForms.test.tsx
│       │   ├── SourceList.tsx
│       │   ├── StudyView.tsx
│       │   ├── YoutubePlayer.tsx
│       │   ├── CueList.tsx
│       │   ├── CueList.test.tsx
│       │   ├── KanaText.tsx
│       │   └── WordPopup.tsx
│       └── lib/
│           ├── aiLines.ts
│           ├── api.ts
│           ├── cues.ts
│           ├── dictionary.ts
│           ├── importMessages.ts
│           ├── katakana.ts
│           ├── katakana.test.ts
│           ├── profile.ts
│           ├── profile.test.ts
│           ├── avatar.ts
│           └── review.ts
└── backend/
    ├── Dockerfile
    ├── docker-entrypoint.sh
    ├── requirements.txt
    ├── requirements-dev.txt
    ├── pytest.ini
    ├── alembic.ini
    ├── alembic/
    │   ├── env.py
    │   └── versions/
    │       ├── 0001_sources_create_sources_table.py
    │       ├── 0002_subtitle_cues_create_subtitle_cues_table.py
    │       ├── 0003_vocabulary_items_create_vocabulary_items_table.py
    │       ├── 0004_users_add_users_and_owner_columns.py
    │       ├── 0005_vocabulary_review_add_review_columns.py
    │       ├── 0006_katakana_add_cue_katakana_and_ai_usage.py
    │       ├── 0007_translation_add_cue_translations.py
    │       ├── 0008_profile_add_display_name.py
    │       └── 0009_avatar_add_avatar_columns.py
    ├── app/
    │   ├── __init__.py
    │   ├── main.py
    │   ├── config.py
    │   ├── database.py
    │   ├── models.py
    │   ├── schemas.py
    │   ├── data/
    │   │   ├── README.md
    │   │   ├── EJDICT_LICENSE
    │   │   └── ejdict.tsv.gz
    │   ├── api/
    │   │   ├── deps.py
    │   │   ├── health.py
    │   │   ├── sources.py
    │   │   ├── dictionary.py
    │   │   ├── vocabulary.py
    │   │   ├── katakana.py          # 字幕のカタカナと AI の使用回数（issue #49）
    │   │   ├── translation.py       # 字幕の日本語訳（issue #52）
    │   │   ├── profile.py           # プロフィール（issue #76）
    │   │   └── explanations.py      # 文法解説（FR-011 実装時）
    │   └── services/
    │       ├── auth.py
    │       ├── sources.py
    │       ├── youtube_transcript.py
    │       ├── subtitle_parser.py
    │       ├── sentence_cues.py
    │       ├── dictionary.py
    │       ├── ejdict.py
    │       ├── inflection.py
    │       ├── vocabulary.py
    │       ├── profile.py
    │       ├── katakana.py
    │       ├── translation.py
    │       ├── groq_client.py
    │       ├── supadata.py
    │       ├── ai_usage.py
    │       └── grammar.py           # 文法解説（FR-011 実装時）
    └── tests/
        ├── conftest.py
        ├── fixtures/
        │   ├── sample.srt
        │   └── sample.vtt
        ├── test_auth.py
        ├── test_health.py
        ├── test_sources.py
        ├── test_source_import.py
        ├── test_dictionary.py
        ├── test_ejdict.py
        ├── test_inflection.py
        ├── test_katakana.py
        ├── test_translation.py
        ├── test_subtitle_parser.py
        ├── test_sentence_cues.py
        ├── test_vocabulary.py
        ├── test_profile.py
        ├── test_supadata.py
        └── test_youtube_transcript.py
```

バックエンドのテストは `backend/tests/` に置く。backend コンテナには `./backend` だけをマウントするため、リポジトリ直下に置くと `docker compose exec backend pytest` から見えない。フロントエンドのテストを入れる場合は `frontend/` の中に置く（入れるかは `docs/workflow-rules.md` の「テストの方針」に従う）。

実装の進みに合わせてファイル分割を変えてよいが、`docs/` と3コンテナ構成は維持する。`pronunciation.py` / `explanations.py` / `ai_usage.py` および対応するサービスは、FR-010〜FR-012 の実装時に追加する。`alembic/` は `sources`、`subtitle_cues`、`vocabulary_items` のマイグレーションを含む。それ以降の表は、対応する機能の実装時にリビジョンを追加する。

---

## 13. Docker Compose 構成

### 13.1 開発環境（ローカル）

```mermaid
flowchart TB
    subgraph Host["ホストマシン"]
        subgraph Compose["Docker Compose"]
            FE["frontend<br/>Next.js :3000"]
            BE["backend<br/>FastAPI :8000"]
            DB[("db<br/>PostgreSQL :5432")]
            BE --> DB
        end
    end
```

- ボリューム: `./frontend:/app`（フロントのソース）、`./backend:/app`（バックのソース）、`postgres_data`（DB の永続化）。フロントの `node_modules` は名前付きボリューム `frontend_node_modules` に分離し、ソースをマウントしても依存関係が隠れないようにする
- 公開ポート: `3000:3000`（Next.js）、`8000:8000`（FastAPI）、`5432:5432`（PostgreSQL）
- 未設定の環境変数は、`.env.example` と同じローカル用ダミー値にフォールバックする

### 13.2 サービス定義（案）

起動の実体は `docker-compose.yml` に置く。概要は次のとおりとする。

```yaml
services:
  frontend:
    build: ./frontend
    ports:
      - "${FRONTEND_PORT:-3000}:3000"
    environment:
      NEXT_PUBLIC_API_BASE_URL: ${NEXT_PUBLIC_API_BASE_URL:-http://localhost:8000}
      WATCHPACK_POLLING: "true"
    volumes:
      - ./frontend:/app
      - frontend_node_modules:/app/node_modules
    depends_on:
      backend:
        condition: service_healthy

  backend:
    build: ./backend
    ports:
      - "${BACKEND_PORT:-8000}:8000"
    environment:
      DATABASE_URL: ${DATABASE_URL:-postgresql+psycopg://app:password@db:5432/subtitle_learning}
      FRONTEND_ORIGIN: ${FRONTEND_ORIGIN:-http://localhost:3000}
      DICTIONARY_API_BASE_URL: ${DICTIONARY_API_BASE_URL:-}
      GROQ_API_KEY: ${GROQ_API_KEY:-}
      GROQ_MODEL: ${GROQ_MODEL:-openai/gpt-oss-120b}
      GROQ_DAILY_REQUEST_LIMIT: ${GROQ_DAILY_REQUEST_LIMIT:-800}
      SUPADATA_API_KEY: ${SUPADATA_API_KEY:-}
      LOG_LEVEL: ${LOG_LEVEL:-INFO}
    volumes:
      - ./backend:/app
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        [
          "CMD",
          "python",
          "-c",
          "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)",
        ]
      interval: 5s
      timeout: 5s
      retries: 10
      start_period: 10s

  db:
    image: postgres:16
    ports:
      - "${POSTGRES_PORT:-5432}:5432"
    environment:
      POSTGRES_USER: ${POSTGRES_USER:-app}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:-password}
      POSTGRES_DB: ${POSTGRES_DB:-subtitle_learning}
    volumes:
      - postgres_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER:-app} -d ${POSTGRES_DB:-subtitle_learning}"]
      interval: 5s
      timeout: 5s
      retries: 10
      start_period: 10s

volumes:
  postgres_data:
  frontend_node_modules:
```

- バックエンドは DB のヘルスチェック成功後に起動する
- backend コンテナは、起動時に `alembic upgrade head` を実行してから Uvicorn を起動する。起動中に手動で適用する場合は `docker compose exec backend alembic upgrade head` を使う
- フロントエンドは、バックエンドの `GET /api/health` が成功してから起動する
- 開発時はソースをマウントし、ホットリロードを有効にする
- stg と本番は Compose を使わず、Vercel と Render に置く（1.2）

---

## 14. データフロー

### 14.1 YouTube字幕を取得して学習する

1. ユーザーがトップ画面に URL を入力する
2. フロントエンドが `POST /api/sources/youtube` を呼び出す
3. バックエンドが動画IDを正規化し、字幕取得サービスを呼び出す
4. 取得成功時、字幕の行を一文ずつにまとめ直し（3.2）、`sources` と `subtitle_cues` を保存する
5. フロントエンドはトップ画面に件数と一覧を出し、返却された `id` の学習画面へのリンクを示す
6. 学習画面が `GET /api/sources/{id}` で字幕を読み込み、プレイヤーと同期する

### 14.2 字幕ファイルを読み込む

1. ユーザーがファイルを選択する
2. フロントエンドが `POST /api/sources/files` で multipart 送信する
3. バックエンドが形式・サイズを検証し、パーサでキューに変換する
4. `sources` と `subtitle_cues` を保存する。フロントエンドはトップ画面に件数と一覧を出し、学習画面へのリンクを示す
5. 学習画面が `GET /api/sources/{id}` で字幕を読み込み、一覧だけを表示する

### 14.3 単語を調べて保存する

1. ユーザーが字幕内の単語をクリックする
2. フロントエンドが `GET /api/dictionary?word=...` を呼び出す
3. バックエンドが語を整形し、同梱の英和辞書と外部辞書APIで引いて、1 つにまとめて返す
4. ポップアップに日本語の意味（無ければ英語の語釈）と発音を表示する
5. 保存時、`POST /api/vocabulary` に単語と出典セリフを渡す。ヘッダーの件数のため、`GET /api/vocabulary` で一覧を取り直す
6. 単語帳画面は `GET /api/vocabulary` で一覧する

### 14.4 文法解説を表示する（FR-011 / FR-012 実装時）

1. ユーザーが学習画面で、対象セリフの文法解説を要求する
2. フロントエンドが `POST /api/explanations/grammar` を呼び出す
3. バックエンドがセリフを正規化してハッシュし、`grammar_explanation_cache` を探す
4. キャッシュがあれば、使用回数を増やさずに解説を返す（`cached: true`）
5. キャッシュがなければ、当日の `ai_usage_daily.request_count` を上限と比較する
6. 上限に達していれば `AI_QUOTA_EXCEEDED` を返し、AI は呼び出さない
7. 上限未満なら Groq 等で解説を生成し、キャッシュへ保存し、使用回数を 1 増やす
8. フロントエンドは解説と、`GET /api/ai/usage`（またはレスポンス内の `usage`）を画面に表示する

### 14.5 仮の表示名を保存する（疎通確認）

仮のフォームは issue #24 で画面から外した。API（3.10）は残しているので、`curl` などから同じ流れを確かめられる。

1. ユーザーがトップ画面のフォームに表示名を入力する
2. フロントエンドが `POST /api/sources` を呼び出す
3. バックエンドが `sources` に 1 行保存する
4. フロントエンドが `GET /api/sources` で一覧を再取得し、画面に表示する

YouTube 字幕の取得（14.1）とファイル読み込み（14.2）は、この仮の作成とは別の API である。

---

## 15. 未確定事項が設計に与える影響

要件定義書の未確定事項のうち、本設計に関わる扱いを再掲する。いずれも確定するまで勝手に拡張しない。

| ID | 設計上の扱い |
|----|----------------|
| TBD-001（提出期限） | 確定済み。レポート提出は 2026-12-03 だったが、2026-12-09 に延びた。本設計の実装範囲は当面 MVP（FR-001〜FR-005）に留める。FR-010 はストレッチ、FR-011 / FR-012 のテーブル・API は本設計に含めるが、実装は MVP 後とする |
| TBD-002（ログイン） | 確定（2026-11-22。必要、Neon Auth で実装する）。`users` テーブルと `user_id`、JWT の確認（6.1）を追加した（issue #37） |
| TBD-003（和訳を MVP に含めるか） | 確定（2026-11-23）。MVP 後に入れた。`cue_translations`（2 章）と 3.9.1 の API を追加した（issue #52） |
| TBD-004（ファイル読み込み方式でよいか） | 本設計では FR-002 を含む。不採用となった場合はアップロードAPIと `source_type=file` を外す |
| TBD-005（公開するか） | 一部確定（2026-11-23、2026-12-03）。開発の正はローカルの Docker Compose。stg と本番を Vercel と Render で公開し、ログイン必須（1.2）。利用者を広げるかは未確定 |

PostgreSQL の採用は 2026-11-21 に確定した。画面の見た目は Duolingo を参考にする方針も、同日に確定した。

---

## 16. テスト設計

方針（いつ、何を書くか）は `docs/workflow-rules.md` の「テストの方針」を正とする。本章は、バックエンドの自動テストの仕組みを書く。

### 16.1 実行方法

```bash
docker compose exec backend pytest
```

backend コンテナの中で実行する。DB コンテナが起動している必要がある。

PR では、GitHub Actions（`.github/workflows/ci.yml`）が同じ `pytest` を自動で走らせる（issue #41）。CI では PostgreSQL 16 をサービスコンテナで立て、`DATABASE_URL` をそこに向ける。テスト用の DB（`_test` 付き）は、手元と同じくテストが自分で作る。フロントエンドは型チェック、自動テスト（Vitest）、ビルドを走らせ、ビルドにはダミーのログイン設定を渡す。

フロントエンドの自動テスト（issue #57 で導入）は、`frontend/` で次を実行する。テストは `frontend/src/**/*.test.{ts,tsx}` に置き、Vitest と Testing Library で、jsdom の上に画面の部品を描いて確かめる。jsdom は画面の位置や幅を測れないので、読みの置き場所の計算は、純粋な関数（`lib/katakana.ts`）のテストで確かめる。

```bash
cd frontend
npm ci
npm test
```

### 16.2 テスト用のデータベース

- 開発用の DB を汚さないよう、同じ PostgreSQL の中に、テスト専用の DB を使う。名前は `DATABASE_URL` の DB 名の末尾に `_test` を付けたもの（既定では `subtitle_learning_test`）。新しい環境変数は増やさない
- テスト用の DB が無ければ、テストの開始時に作る。そのあと Alembic の `upgrade head` を当て、本番と同じマイグレーションで表を作る
- `app.database` は import した時点で接続を作り、`GET /api/health` もこの接続を使う。そのため `tests/conftest.py` は、アプリを import する前に `DATABASE_URL` をテスト用の DB に書き換える
- テスト用の DB は `postgres_data` ボリュームの中にある。`docker compose down -v` で消えても、次のテストの実行時に作り直される

### 16.3 テストごとの後片付け

- 各テストは 1 つのトランザクションの中で動き、終わったらロールバックする。テストで保存した行は、テスト用の DB にも残らない
- API の中の `session.commit()` は、SQLAlchemy の `join_transaction_mode="create_savepoint"` によってセーブポイントの確定になる。外側のトランザクションは確定しない
- API が使うセッションは、`app.dependency_overrides[get_session]` でテスト用のセッションに差し替える
- 1 つのトランザクションの中では、PostgreSQL の `now()` は同じ時刻を返す。並び順を確かめるテストでは、`created_at` を明示した行を直接入れる

### 16.4 外部サービスの差し替え

- テストでは YouTube にも oEmbed にも接続しない。API のテストでは `app.services.youtube_transcript` の `fetch_english_transcript` と `fetch_video_title` を差し替える
- サービスの単体テストでは、`YouTubeTranscriptApi` と `urllib.request.urlopen` を差し替えて、エラーの対応とタイトルの読み取りを確かめる
- 字幕ファイルのサンプルは `backend/tests/fixtures/` に置く
- テストでは Neon Auth にも接続しない。`tests/conftest.py` がテスト用の Ed25519 の鍵を作り、`app.services.auth.signing_key_for` をその公開鍵を返す関数に差し替える。`NEON_AUTH_BASE_URL` はテスト用の値（`https://auth.test.invalid/neondb/auth`）にする
- `client` は利用者 A としてログインした状態（`Authorization` ヘッダー付き）。ログインなしは `anon_client`、別の人は `make_token(sub=...)` で作った通行証を渡す。行を直接入れるテストは、`user` / `other_user` を持ち主にする
- 公開鍵（JWKS）の読み取りは、`PyJWKClient.fetch_data` を差し替えて確かめる
- テストでは辞書APIにも接続しない。`app.services.dictionary` の `requests.get` を差し替え、成功・404・タイムアウト・想定しない応答を作る。応答の例は、実際の Free Dictionary API の形を縮めてテストの中に書く
- `test_dictionary.py` では英和辞書（`app.services.ejdict.japanese_meanings` と `all_meanings`）も差し替え、既定は「どの語も載っていない」にする。英和辞書の実データは `test_ejdict.py` と `test_inflection.py` で読む（同梱しているのでネットワークは使わない）

### 16.5 E2E（issue #40）

大事な流れを 1 本だけ、ブラウザを自動で操作して通しで確かめる。道具は Playwright（Chromium）。`e2e/` に、`frontend/` とは別の `package.json` で置く（画面のイメージや型チェックに E2E の依存を混ぜないため）。

- **相手**: 動いている stg（https://pbl-individual-stg.vercel.app）。`E2E_BASE_URL` で変えられる。ログインは本物の Neon Auth、辞書も本物を使う。stg は `dev` の最新が動いているので、PR で走らせても、確かめるのは PR の変更ではなく、いまの stg である
- **流れ**: ログイン → 自分で書いた短い英文の字幕（`e2e/fixtures/e2e-sample.srt`）を取り込む → 学習画面を開く → `window` を押して意味を出す → 単語帳に保存 → 単語帳に出ることを確かめる
- **AI**: カタカナと日本語訳はオンにしない（新しいブラウザでは最初はオフ。オフであることも確かめる）。AI の回数を使わないため
- **ログインの値**: GitHub Secrets の `E2E_USER_EMAIL` / `E2E_USER_PASSWORD`（stg の Neon Auth に作った E2E 専用のアカウント）。値はリポジトリや会話に書かない。空なら、テストは失敗ではなくスキップになる
- **待ち時間**: Render の無料プランは止まっていると起動に約 1 分かかる。API を待つ所は 2 分、1 本全体は 5 分まで待つ。ログイン後の最初の一覧の取得が起動中のエラー（502 など）になったときは、`GET /api/health` が 200 になるまで 5 秒おきに 2 分まで待ってから続ける。辞書や保存を何度も呼ばないよう、やり直し（retry）はしない
- **後片付け**: 成功しても失敗しても、保存した単語（`DELETE /api/vocabulary/{id}`）と取り込んだ字幕（`DELETE /api/sources/{id}`）を消す。前の回が途中で止まって残ったもの（表示名が `e2e-sample.srt` の字幕と、そのセリフの `window`）も、始めに消す。API の住所は、ログイン後にトップが一覧を取りに行く先から知り、通行証は画面と同じく `/api/auth/token` から取る
- **秘密の扱い**: trace・動画・HTML のレポートは作らない。失敗したときの `test-results/`（`error-context.md`）には入力欄の値（パスワード）が書かれるので、CI では画面の写真（`.png`）だけを、3 日だけ残す形でアップロードする
- **CI**: `.github/workflows/e2e.yml`。`dev` / `main` 向けの PR と、手動（workflow_dispatch）で走る。1 つのアカウントを使うので同時には走らせず、順番待ちにする。Secrets が空なら、ブラウザの用意もせずにスキップする

```bash
cd e2e
npm ci
npx playwright install chromium
E2E_USER_EMAIL=... E2E_USER_PASSWORD=... npx playwright test
```

---

## 変更履歴

| バージョン | 日付 | 変更者 | 変更内容 |
|-----------|------|--------|----------|
| 0.1 | 2026-11-21 | Edgar | 初版作成（たたき台。未確定事項を設計へ反映） |
| 0.2 | 2026-11-21 | Edgar | データベースを PostgreSQL に確定 |
| 0.3 | 2026-11-21 | Edgar | 構成図・ER図・Docker 構成図を Mermaid に書き換え |
| 0.4 | 2026-11-21 | Edgar | TBD-001 確定を反映。文法解説キャッシュと AI 使用回数のテーブル・API・環境変数（`GROQ_API_KEY` 等）を追加。UI 方針（Duolingo 風）を追記 |
| 0.5 | 2026-11-21 | Griff | ヘルスチェックに DB 接続結果を追加。技術スタックの版を確定。Compose のダミー値フォールバックと `frontend_node_modules` を追記 |
| 0.6 | 2026-11-21 | Griff | DB ヘルスチェックに start_period を追加。フロントエンドはバックエンドのヘルスチェック成功後に起動する。ディレクトリ構成に verification-log を追加 |
| 0.7 | 2026-11-21 | Griff | Alembic を採用し、`sources` の初回マイグレーションと仮の `POST /api/sources`・`GET /api/sources` を追加。起動時のマイグレーション適用を追記 |
| 0.8 | 2026-11-21 | Griff | pytest と httpx を `requirements-dev.txt` で追加。テストを `backend/tests/` に置き、ディレクトリ構成を直した。テスト用 DB とロールバックの仕組み（16 章）を追記 |
| 0.9 | 2026-11-21 | Griff | `subtitle_cues` のマイグレーション（0002）、`POST /api/sources/youtube`・`POST /api/sources/files`・`GET /api/sources/{source_id}` の詳細（URL の形、字幕の優先順、タイトル、エラーの message、解析の規則）を追記。技術スタックの版、タイムアウト、テストでの外部サービスの差し替え（16.4）を追記 |
| 0.10 | 2026-11-22 | Griff | トップ画面（5.1）を URL 入力とファイル選択に置き換えた。取り込み中・成功・失敗の表示と、送る前のファイルの確認を追記。フロントエンドのモジュール（4.2）とディレクトリ構成を更新し、仮のフォームを外した |
| 0.11 | 2026-11-22 | Griff | 学習画面（5.1）の読み込み失敗・ファイルの字幕・並べ方・再生できない動画の扱いを追記。同期（5.3）に、位置の読み取り間隔、重なった行の扱い、枠の中のスクロールを追記。単語の分け方（5.4）、トップから学習画面への導線、モジュール（4.2）、ディレクトリ構成、データフロー（14.1 / 14.2）を更新 |
| 0.12 | 2026-11-22 | Griff | 単語の意味取得API（3.5）の応答を品詞ごとの `meanings` に変え、語の整形、`'s` の引き直し、エラーの条件、外部APIを Free Dictionary API に確定した。学習画面（5.1）に単語ポップアップの動きを追記。単語の切り出し（5.4）、モジュール（4.1 / 4.2）、技術スタック、環境変数、データフロー（14.3）、テストでの差し替え（16.4）、ディレクトリ構成を更新 |
| 0.13 | 2026-11-22 | Griff | `vocabulary_items` のマイグレーション（0003）と一意制約（`word`, `cue_id`）を追記。単語帳API（3.6）の整形・確認・二重保存（200 で既存を返す）を追記。全画面共通のヘッダーと保存済みの単語数、ポップアップからの保存、単語帳画面（5.1）を追記。モジュール（4.1 / 4.2）、画面と機能の対応（5.2）、データフロー（14.3）、ディレクトリ構成を更新。PR #35 のレビューを受けて、単語帳の中身を `app.services.vocabulary` に分け（4.1）、単語の長さの上限（整形後 64 文字）、出典の行と再生中の行が重なったときの見せ方、ヘッダーの件数を取れなかったときの表示を追記 |
| 0.14 | 2026-11-22 | Griff | YouTube の字幕を取り込むときに一文ずつの行にまとめ直す規則（3.2）を追記。モジュール（4.1）、ログの例（8.3）、データフロー（14.1）、ディレクトリ構成を更新 |
| 0.15 | 2026-11-22 | Griff | 単語の意味取得API（3.5）に英和辞書 EJDict の日本語の意味（`japanese_meanings`）を加え、英和だけに載っている語・英英辞書の障害のときの扱いを追記。単語ポップアップ（5.1）を日本語の意味を出す形に変え、単語帳に保存する意味を日本語にした。構成図、モジュール（4.1）、単語の切り出し（5.4）、技術スタック、データフロー（14.3）、テストでの差し替え（16.4）、ディレクトリ構成を更新 PR #38 のレビューを受けて、英英辞書につながらないときの `'s` の引き直しを追記 |
| 0.16 | 2026-11-23 | Griff | ログイン（FR-009、issue #37）を追加。`users` テーブルと `sources` / `vocabulary_items` の `user_id`、一意制約の作り直し（2 章、マイグレーション 0004）、API ごとのログインの要否と 401・404 の使い分け（3 章）、認証（6.1）を本文にした。CORS（6.3）、環境変数（6.4 / 11 章）、`UNAUTHORIZED`（7.2）、TBD-002（15 章）、モジュール（4.1 / 4.2）、テストでの JWT（16.4）、ディレクトリ構成を更新。stg を公開していることに合わせ、公開環境（1 章）・秘密情報・TBD-005 の記述を直した |
| 0.17 | 2026-11-23 | Griff | CI（issue #41）を追加。テストの実行方法（16.1）、ディレクトリ構成、ログイン画面・登録画面を `force-dynamic` にしたこと（4.2）を追記 |
| 0.18 | 2026-11-23 | Griff | 変化形の単語を元の形で英和辞書から引く（issue #43）。単語の意味取得API（3.5）に `base_form` と `inflection`、引き直しの規則、「〜した」への言い換えを追記。単語ポップアップと単語帳の保存（5.1）、モジュール（4.1）、テストでの差し替え（16.4）を更新 |
| 0.19 | 2026-11-23 | Griff | 復習カード（FR-006、issue #45）を追加。`vocabulary_items` に `review_status` と `last_reviewed_at`（2 章、マイグレーション 0005）、復習の答えを記録する API（3.6）、復習画面（5.1 / 5.2）、モジュール（4.1 / 4.2）、ディレクトリ構成を更新 |
| 0.20 | 2026-11-23 | Griff | 画面の骨組みを左のメニューに作り直した（issue #48）。5.1 に「全画面の骨組み」を追記し、トップ・単語帳・復習・学習画面の並べ方の変更を反映。見た目（5.5）、モジュール（4.2、`AppHeader` → `AppShell`）、ディレクトリ構成を更新 |
| 0.21 | 2026-11-23 | Griff | 字幕のカタカナの読み（FR-010）と AI の使用回数（FR-012）を追加（issue #49）。CMUdict 案から、Groq で字幕の行ごとに作って保存する形に変更。`cue_katakana` と `ai_usage_daily`（2 章、マイグレーション 0006）、3.7 を書き直し、3.9、エラーコード（`AI_RATE_LIMITED`）、外部に送るデータ（6.3.1）、学習画面（5.1）、モジュール、技術スタック、環境変数、性能、ディレクトリ構成を更新 |
| 0.22 | 2026-11-23 | Griff | 字幕の日本語訳（FR-007）を追加（issue #52）。`cue_translations`（2 章、マイグレーション 0007）、3.9.1、学習画面（5.1）、画面と機能の対応（5.2）、外部に送るデータ（6.3.1）、モジュール、性能、ディレクトリ構成、未確定事項（TBD-003）を更新 |
| 0.23 | 2026-11-24 | Griff | YouTube に断られたときに Supadata で字幕を取る処理を追加（issue #54）。構成図、3.2（取り方、エラーの当てはめ）、モジュール、外部に送るデータ（6.3.1）、ログの例、性能、技術スタック、環境変数、Compose の例、ディレクトリ構成を更新 |
| 0.24 | 2026-11-29 | Griff | カタカナの読みを `<ruby>` から、英文に重ねた別の層に置く形に変更（issue #57）。学習画面（5.1）、テスト設計（16.1、フロントエンドの自動テスト）、ディレクトリ構成を更新 |
| 0.25 | 2026-11-29 | Griff | 単語帳と復習が空のときの案内を、手順と緑のボタンのある形に変更（issue #59）。単語帳画面・復習画面（5.1）、モジュール、ディレクトリ構成を更新 |
| 0.26 | 2026-11-29 | Griff | トップの取り込みカードの見た目を変更（issue #61）。見出しを 1 段にして印を付け、説明文と「または動画 ID」を外し、字幕ファイルを点線の枠（ドラッグ＆ドロップ、選んだその場での確認）にした。トップ画面（5.1）、モジュール、ディレクトリ構成を更新。モックの選択肢の呼び名で書いていた所（issue #48、#59）を、形の説明に言い換えた |
| 0.27 | 2026-11-29 | Griff | アプリのアイコン（ヘッドホンをしたクマ）を追加（issue #62）。5.5 に「アプリのアイコン」（ファイル、作り方、出どころ）を追記。全画面の骨組み（5.1）のマーク、`proxy.ts` でアイコンを確かめないこと、モジュール（`AppMark`）、ディレクトリ構成を更新 |
| 0.28 | 2026-12-06 | Griff | YouTube が `YouTubeRequestFailed` で断ったときも Supadata に頼むようにした（issue #66）。3.2 に、頼む断り方・頼まない断り方と、キーが無いときの文を追記 |
| 0.29 | 2026-12-06 | Griff | 学習画面の字幕の欄の上まわりを整えた（issue #68）。AI の注意書きと操作説明をやめ、使用回数を右端の小さな `AI ◯/◯` にし、混み合いの待ちを赤い帯から行の中の 1 行に変えた |
| 0.30 | 2026-12-06 | Griff | 本番環境の構成（1.2 の表）を書き、秘密情報の置き方（6.4）と TBD-005 を直した。レポートの提出期限が 2026-12-09 に延びたことを書いた（#8） |
| 0.31 | 2026-12-06 | Griff | E2E（issue #40）を追加。16.5、ディレクトリ構成を追記。E2E で取り込んだ字幕を片付けるため、`DELETE /api/sources/{source_id}`（3 章、3.4）を追加 |
| 0.32 | 2026-12-07 | Griff | ログインの確認が終わったときに、各画面の中身が作り直されて取り込みの結果などが消える不具合を直した（issue #72）。5.1「全画面の骨組み」に、中身を同じ入れ物に置くことを追記 |
| 0.33 | 2026-12-08 | Griff | プロフィール（FR-013）を追加（issue #76）。`users.display_name`（2 章、マイグレーション 0008）、3.6.1、API の表、モジュール、全画面の骨組みとプロフィール画面（5.1）、画面と機能の対応（5.2）、入力の確かめ（6.2）、CORS の `PUT`（6.3）、ディレクトリ構成を更新 |
| 0.34 | 2026-12-08 | Griff | プロフィールのアイコン（動物と小物、ごほうびの条件）を追加（issue #80）。`users.avatar_animal` / `avatar_accessory`（2 章、マイグレーション 0009）、3.6.1（`avatar`、`accessories`、`PUT /api/profile/avatar`）、API の表、モジュール、プロフィール画面（5.1）、入力の確かめ（6.2）、ディレクトリ構成を更新。プロフィール画面の帯の説明の句点の抜けを直した |
| 0.35 | 2026-12-08 | Griff | 3.6.1 に、デプロイの間に古い API が `avatar` と `accessories` を返さないとき、画面が未設定として埋めることを追記（issue #80） |
