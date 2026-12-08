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

初回はイメージのビルドと PostgreSQL の初期化があるため、起動まで少し時間がかかります。バックエンドはデータベースのヘルスチェックが成功してから起動し、その起動時に `alembic upgrade head` を実行してから API を起動します。フロントエンドはそのあと、`GET /api/health` が成功してから起動します。

| サービス | URL | 説明 |
|----------|-----|------|
| frontend | http://localhost:3000 | トップページ（YouTube の URL とファイルから字幕を取り込み、一覧を表示）、学習画面（`/study/{source_id}`）、単語帳（`/vocabulary`） |
| backend | http://localhost:8000/api/health | ヘルスチェック（FastAPI） |
| db | localhost:5432 | PostgreSQL |

`.env` を置かない場合、`docker-compose.yml` は `.env.example` と同じローカル用のダミー値を使います。`POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` を変えるときは、`DATABASE_URL` も同じ値に合わせてください。`.env` はリポジトリに含めません。

## ログイン

ヘルスチェック以外の画面と API は、ログインが要ります（FR-009）。ログインは Neon Auth に任せ、アプリはパスワードを持ちません。開発用にログインを省く仕組みはないので、手元でも Neon Auth を使います。

`.env` に次の 2 つを書き、`docker compose up --build` で起動し直します（値はリポジトリや会話に書きません）。

- `NEON_AUTH_BASE_URL`: Neon Console の Auth の画面にある Auth URL（`https://ep-xxxx.neonauth.<地域>.aws.neon.tech/neondb/auth` の形）。`localhost` からのログインは Neon Auth が最初から許可しています
- `NEON_AUTH_COOKIE_SECRET`: 画面がログインの Cookie に署名する秘密。`openssl rand -base64 32` で作った 32 文字以上の文字列

どちらかが無いと、画面は「NEON_AUTH_BASE_URL が設定されていません。」のようなエラーになり、API はログインが要る呼び出しにすべて 401 を返します。`APP_ENV` を `stg` / `prod` にしたときは、`NEON_AUTH_BASE_URL` が無いと API が起動しません。

画面を開くとログイン画面（`/auth/sign-in`）に移ります。初めてのときは「新しく登録する」から、メールアドレスとパスワード（8 文字以上）で登録します。登録するとログイン画面に戻るので、同じメールアドレスとパスワードでログインします。単語帳と取り込んだ動画は、ログインした人ごとに分かれます。

以下の `curl` の例で、ヘルスチェック以外を試すときは、ログインの通行証（JWT）を付けます。通行証は、ログインした画面のブラウザの開発者ツールのコンソールで次を実行すると表示できます（期限は 15 分）。

```js
(await (await fetch("/api/auth/token")).json()).token
```

```bash
TOKEN=（上で表示した通行証）
curl -fsS http://localhost:8000/api/vocabulary -H "Authorization: Bearer $TOKEN"
```

通行証が無い・期限切れ・正しくないときは HTTP 401 `{"error":{"code":"UNAUTHORIZED","message":"ログインしてください。","details":{}}}` です。他人の単語や動画を ID で指定したときは HTTP 404 です。

## 字幕のカタカナと日本語訳（AI）

学習画面の字幕の欄にある「カタカナ」のスイッチをオンにすると、字幕の英文の上に、ネイティブの話し方に近いカタカナの読みを振ります（issue #49）。読みは AI（Groq の無料枠、`openai/gpt-oss-120b`）が 20 行ずつ作り、DB に保存して使い回します。

隣の「日本語訳」のスイッチをオンにすると、字幕の英文の下に一文ごとの日本語訳を出します（issue #52）。訳もカタカナと同じ AI で 20 行ずつ作り、保存して使い回します。どちらも最初はオフで、オン・オフはブラウザが覚えます。

使うには、Groq に登録して API キーを発行し、`.env` に書きます（キーは会話やリポジトリに書かないでください）。

- `GROQ_API_KEY`: Groq の API キー。空なら、カタカナと日本語訳だけが「つながりませんでした」になり、ほかは動きます
- `GROQ_DAILY_REQUEST_LIMIT`: 1 日に AI を呼ぶ回数の上限（既定 800。Groq の無料枠 1,000 回より少し低く）。カタカナと日本語訳で共通に数えます。上限に達すると、その日は新しい読みや訳を作りません
- `GROQ_MODEL`: 既定の `openai/gpt-oss-120b` のままで使います（Groq のモデル名は「提供元/名前」の形です）

`.env` を変えたら、`docker compose up -d backend` でバックエンドを起動し直してください。今日の使用回数は `GET /api/ai/usage` で見られます。字幕の英文は Groq に送られます（利用者の情報は送りません）。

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

表示名の保存と一覧:

```bash
curl -fsS -X POST http://localhost:8000/api/sources \
  -H 'Content-Type: application/json' \
  -d '{"title":"仮のタイトル"}'

curl -fsS http://localhost:8000/api/sources
```

`POST /api/sources` は HTTP 201 で保存した 1 件を返します。`GET /api/sources` は `{"items":[...]}` を、新しい順で返します。これは疎通確認用の仮の API で、画面からは使いません（トップページの一覧は `GET /api/sources` を使います）。

空の表示名や、空白を除いて 500 文字を超える表示名は HTTP 400 です。

```json
{"error":{"code":"INVALID_REQUEST","message":"表示名を入力してください。","details":{}}}
```

字幕の取り込みと取得（API）:

```bash
# YouTube の URL から英語字幕を取り込む（動画 ID だけなら {"video_id":"jNQXAC9IVRw"}）
curl -fsS -X POST http://localhost:8000/api/sources/youtube \
  -H 'Content-Type: application/json' \
  -d '{"url":"https://www.youtube.com/watch?v=jNQXAC9IVRw"}'

# 手元の .srt / .vtt（UTF-8、2MB まで）を取り込む
curl -fsS -F file=@backend/tests/fixtures/sample.srt http://localhost:8000/api/sources/files

# ソースと字幕を取得する（{source_id} は上の応答の id）
curl -fsS http://localhost:8000/api/sources/{source_id}

# ソースを消す（字幕の行も消える。単語帳の語は残る）
curl -fsS -X DELETE http://localhost:8000/api/sources/{source_id}
```

トップページ http://localhost:3000 からも、URL の入力とファイルの選択で同じ取り込みができます。成功すると件数が表示され、一覧に追加されます。

件数の横の「学習を始める」か、一覧のタイトルを押すと、学習画面 `/study/{source_id}` が開きます。YouTube の字幕では、動画と字幕を並べて表示し、再生中のセリフを緑で示します。行を押すと、そのセリフから再生します。ファイルの字幕では、動画を出さずに字幕の一覧だけを表示します。学習画面で字幕の単語を押すと、画面の下に意味と発音記号が出ます。「単語帳に保存」を押すと、単語・意味・発音・出てきたセリフが単語帳に残ります。ヘッダーの「単語帳」に保存済みの単語数が出ます。単語帳 `/vocabulary` では、一覧、出典の学習画面を開く（出てきた行に印が付く）、削除ができます。

単語の意味（API）:

```bash
curl -fsS 'http://localhost:8000/api/dictionary?word=hello'
```

`{"word":"hello","pronunciation":"/həˈləʊ/","meanings":[{"part_of_speech":"noun","definitions":[...]}, ...],"japanese_meanings":["(電話の応答で)もしもし;...", ...],"base_form":null,"inflection":null}` を返します。`failed` や `friends` のような変化形が英和辞書に無いときは、元の形（`fail`）の日本語の意味を返し、`base_form` に元の形、`inflection` に変化の名前（`過去形・過去分詞` など）を入れます。日本語の意味（`japanese_meanings`）は同梱の英和辞書 EJDict から、発音記号と英語の語釈（`meanings`）は無料の Free Dictionary API をバックエンドから呼んで取ります（どちらも登録不要）。どちらの辞書にもない語は HTTP 404 `WORD_NOT_FOUND`、英字でない語は HTTP 400 `INVALID_REQUEST`、英和辞書にない語で Free Dictionary API につながらないときは HTTP 502 `EXTERNAL_API_ERROR` です。

単語帳（API）:

```bash
# 保存する（source_id / cue_id / definition / pronunciation / source_sentence は省略できる）
curl -fsS -X POST http://localhost:8000/api/vocabulary \
  -H 'Content-Type: application/json' \
  -d '{"word":"hello","definition":"名詞: A greeting.","pronunciation":"/həˈləʊ/","source_sentence":"Hello, how are you?"}'

# 一覧（新しい順）
curl -fsS http://localhost:8000/api/vocabulary

# 削除（{item_id} は上の応答の id）
curl -fsS -X DELETE http://localhost:8000/api/vocabulary/{item_id}

# 復習カードの答えを記録する（result は known＝覚えた / learning＝まだ）
curl -fsS -X POST http://localhost:8000/api/vocabulary/{item_id}/review \
  -H 'Content-Type: application/json' \
  -d '{"result":"known"}'
```

復習は画面の「復習」（`/review`）から行います。単語帳の単語をカードで出し、めくって意味を見たら「覚えた」「まだ」を押します。次に開いたときは、「まだ」と、まだ答えていない単語から出します。

新しく保存すると HTTP 201、同じ字幕行の同じ単語がもうあるときは HTTP 200 で、すでにある 1 件を返します（二重には保存しません）。英字でない単語は HTTP 400 `INVALID_REQUEST`、存在しない ID の削除は HTTP 404 `NOT_FOUND` です。

プロフィール（API。issue #76、#80）:

```bash
# 表示名と学習の記録（単語帳の数、復習した数、最近 8 週の保存数）
curl -fsS http://localhost:8000/api/profile

# 表示名を保存する（前後の空白を除いて 1〜20 文字）
curl -fsS -X PUT http://localhost:8000/api/profile \
  -H 'Content-Type: application/json' \
  -d '{"display_name":"山田 太郎"}'

# アイコンの動物と小物を保存する（どちらも null で、頭文字の丸に戻る）
curl -fsS -X PUT http://localhost:8000/api/profile/avatar \
  -H 'Content-Type: application/json' \
  -d '{"animal":"cat","accessory":"ribbon"}'
```

画面では、左のメニューの一番下（名前とメールアドレスの所）を押すと、プロフィール（`/profile`）が開きます。「アイコンを変える」で、動物（12 種）と小物を選べます。リボン以外の小物は、単語帳の単語数や覚えた数が条件に届くと使えるようになります（issue #80）。空の名前や 20 文字を超える名前は HTTP 400 `INVALID_REQUEST` で、`message` に理由が入ります。

取り込みに成功すると HTTP 201 で、保存したソースと `cue_count`（保存した字幕の行数）を返します。字幕が取れない動画は HTTP 422 `YOUTUBE_TRANSCRIPT_UNAVAILABLE`、対応していない形式は HTTP 400 `UNSUPPORTED_SUBTITLE_FORMAT`、2MB を超えるファイルは HTTP 413 `FILE_TOO_LARGE` です。YouTube の字幕取得は非公式のライブラリを使うため、取れないときは字幕ファイルを使ってください。何度も続けて取得すると、YouTube に一時的に止められることがあります。

YouTube は、クラウドのサーバー（stg の Render など）からの字幕の取得を断ります。そのため、YouTube に断られたときだけ、外部サービス [Supadata](https://supadata.ai/) に字幕を取ってもらいます（issue #54）。手元では YouTube から直接取れるので、Supadata は使いません。

- `SUPADATA_API_KEY`: Supadata の API キー。stg / 本番では Render の環境変数に入れます。空なら Supadata を呼ばず、「YouTube への接続が一時的に制限されています」になります。手元では無くても動きます（キーは会話やリポジトリに書かないでください）
- 無料プランは月 100 回までです（字幕のある動画は 1 本で 1 回。取り込んだ字幕は保存するので、開き直しても数えません）。使い切ると、その月は「上限の回数に達しました」になります。自動で課金はされません
- 自動テストでは、手元の `.env` にキーがあっても本物の Supadata は呼びません

## マイグレーション

`sources` テーブルは Alembic の最初のリビジョン（`0001_sources`）、`subtitle_cues` テーブルは 2 つ目のリビジョン（`0002_subtitle_cues`）、単語帳の `vocabulary_items` テーブルは 3 つ目のリビジョン（`0003_vocabulary_items`）で作ります。`docker compose up` では backend コンテナの起動時に適用されます。ボリュームを消してコンテナを作り直しても、同じマイグレーションで表が作られます。

起動中のコンテナに手動で適用する場合:

```bash
docker compose exec backend alembic upgrade head
```

`backend/requirements.txt` または `backend/requirements-dev.txt` を変えたとき（Alembic の追加を含む）は、イメージを作り直してから起動します。

```bash
docker compose up --build
```

## テスト

バックエンドの自動テストは pytest で書いています。コンテナを起動した状態で、次を実行します。

```bash
docker compose exec backend pytest
```

- テストは、開発用の DB（`subtitle_learning`）ではなく、同じ PostgreSQL の中のテスト専用の DB（`subtitle_learning_test`）を使います。無ければ最初の実行時に作り、マイグレーションを当てます
- 各テストは終わるとロールバックするので、テスト用の DB にもデータは残りません
- テスト用の依存（pytest、httpx）は `backend/requirements-dev.txt` にあります。`docker compose up --build` で作るイメージに入ります

フロントエンドの自動テストは Vitest で書いています（issue #57 から）。`frontend/` で次を実行します。

```bash
cd frontend
npm ci
npm test
```

仕組みの詳細は `docs/design.md` の「16. テスト設計」を参照してください。

### PR で自動で走るもの（CI）

`dev` / `main` 向けの PR を出すと、GitHub Actions（`.github/workflows/ci.yml`）が次を自動で走らせ、結果を PR に出します。

- バックエンド: `pytest`（PostgreSQL 16 を CI の中で立てます）
- フロントエンド: 型チェック（`npx tsc --noEmit`）、自動テスト（`npm test`。Vitest）、ビルド（`npx next build`）

本物の秘密は使いません。ビルドにはダミーのログイン設定を渡しています。

### E2E（Playwright）

大事な流れを 1 本だけ、動いている stg（https://pbl-individual-stg.vercel.app）を相手に、ブラウザを自動で操作して確かめます（issue #40）。ログイン → 字幕ファイルの取り込み → 学習画面 → 単語の意味 → 単語帳に保存 → 単語帳に出る、の順です。取り込んだ字幕と保存した単語は、最後に消します。カタカナと日本語訳はオンにしません。

```bash
cd e2e
npm ci
npx playwright install chromium
E2E_USER_EMAIL=... E2E_USER_PASSWORD=... npx playwright test
```

- ログインには、stg の Neon Auth に作った E2E 専用のアカウントを使います。値はリポジトリに書きません。指定しなければ、テストはスキップになります
- 手元の Docker Compose を相手にするときは `E2E_BASE_URL=http://localhost:3000` を付けます（手元の Neon Auth に同じアカウントが要ります）
- 失敗すると `e2e/test-results/` に画面などが残ります。入力したパスワードも書かれるので、人に渡さないでください
- `dev` / `main` 向けの PR と手動で、GitHub Actions（`.github/workflows/e2e.yml`）でも走ります。GitHub Secrets の `E2E_USER_EMAIL` / `E2E_USER_PASSWORD` が空なら、スキップします

## 停止

```bash
docker compose down
```

データベースのデータは `postgres_data` ボリュームに残ります。データとフロントエンドの依存関係ボリュームも消す場合は `docker compose down -v` を使います。

## 開発

`frontend/` と `backend/` はコンテナにマウントしているため、ソースの変更は再ビルドなしで反映されます。フロントエンドは Next.js の開発サーバ、バックエンドは Uvicorn の `--reload` です。

`frontend/package.json`、`backend/requirements.txt`、`backend/requirements-dev.txt` を変えたときは、イメージを作り直します。

```bash
docker compose up --build
```

フロントエンドの `node_modules` は名前付きボリューム `frontend_node_modules` に置いています。依存関係が古いときは `docker compose down -v` のあと、もう一度 `docker compose up --build` してください。

## 同梱しているデータとライセンス

- 英和辞書 **EJDict**（[kujirahand/EJDict](https://github.com/kujirahand/EJDict)）: パブリックドメイン（[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/deed.ja)）。`backend/app/data/ejdict.tsv.gz` に同梱しています。取得元の版、ライセンスの全文（`backend/app/data/EJDICT_LICENSE`）、作り直し方は [`backend/app/data/README.md`](backend/app/data/README.md) にあります

## この段階で入れていないもの

- ヘッダーの連続学習日数と XP（NFR-008）。
