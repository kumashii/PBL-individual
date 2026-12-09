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

## 2026-11-21 細い道（issue #2、`feature/alembic-sources-thin-path`）

`dev` から切ったブランチで、Alembic、`sources`、仮の作成・一覧、トップページのフォームを確認した。

### 確認内容

- `docker compose up --build -d` で frontend、backend、db が起動する。backend の起動ログに `alembic upgrade head`（`Running upgrade -> 0001_sources`）が出る
- `GET /api/health` が DB 接続時は HTTP 200、DB 停止時は HTTP 503
- `POST /api/sources` と `GET /api/sources`
- トップページのフォームから表示名を保存し、一覧の先頭に出ること。同じ行が DB にあること
- `docker compose down -v` のあと `docker compose up -d --wait` で、マイグレーションが同じ `sources` を作り直すこと
- CORS のプリフライトが `http://localhost:3000` を許可すること

### 結果

成功。

| 確認 | 結果 |
|------|------|
| 起動順 | db が healthy → backend が `alembic upgrade head` のあと healthy → frontend が起動 |
| `GET /api/health`（db 起動中） | HTTP 200、`{"status":"ok","db":"ok"}` |
| `GET /api/sources`（0件） | HTTP 200、`{"items":[]}` |
| `POST /api/sources` `{"title":"  仮のタイトル  "}` | HTTP 201。`title` は前後の空白を除いた `仮のタイトル`。`source_type` は `file`、`language` は `en`、`youtube_video_id` と `original_filename` は null。`created_at` は `2026-11-21T10:16:59.692305Z` |
| 続けて `二件目` を POST したあとの `GET /api/sources` | 新しい順。先頭が `二件目` |
| `{"title":"   "}` | HTTP 400、`INVALID_REQUEST`、`表示名を入力してください。` |
| `title` なし | HTTP 400、`INVALID_REQUEST`、`入力内容を確認してください。` |
| 501 文字の `title` | HTTP 400、`INVALID_REQUEST`、`表示名は500文字以内にしてください。` |
| `OPTIONS /api/sources`（Origin `http://localhost:3000`、method POST） | `access-control-allow-origin: http://localhost:3000`、`access-control-allow-methods: GET, POST, DELETE, OPTIONS` |
| 別オリジン `http://evil.example` の GET | `access-control-allow-origin` は付かない |
| `sources` の列 | `id` uuid NOT NULL `gen_random_uuid()`、`source_type` varchar(20) NOT NULL、`title` varchar(500) NULL、`youtube_video_id` varchar(32) NULL、`original_filename` varchar(500) NULL、`language` varchar(16) NOT NULL `'en'`、`created_at` timestamptz NOT NULL `now()` |
| 制約 | 主キー `id`。`source_type` は `youtube` / `file`。`youtube` のとき `youtube_video_id` は NOT NULL。`other` と、動画IDなしの `youtube` は INSERT が拒否された |
| インデックス | `sources_pkey`、`ix_sources_youtube_video_id`、`ix_sources_created_at` |
| `alembic current` と手動の `alembic upgrade head` | `0001_sources (head)`。2回目の upgrade は何もしない |
| http://localhost:3000 | HTTP 200。表示名のフォームと、DB にある `cors確認` / `二件目` / `仮のタイトル` が一覧に出る |
| 画面で `画面からの保存` を送信 | 入力が空になり、一覧の先頭に `画面からの保存` が出た。DB の最新行も同じ title、`source_type=file`、`language=en` |
| `docker compose down -v` のあと `docker compose up -d --wait` | 起動ログが再び `Running upgrade -> 0001_sources`。`\d sources`、制約、インデックスは作り直し前と diff なし。`alembic_version` は `0001_sources`。行数は 0。`GET /api/sources` は `{"items":[]}`。`GET /api/health` は HTTP 200 |
| 作り直し後の `POST /api/sources` `{"title":"再作成後"}` | HTTP 201 |
| 作り直し後に `docker compose stop db` | `GET /api/health` は HTTP 503、`{"status":"error","db":"error"}`。frontend は HTTP 200 |
| `docker compose start db` のあと | `GET /api/health` は HTTP 200、`{"status":"ok","db":"ok"}` に戻る |

PostgreSQL は `source_type IN ('youtube', 'file')` を `= ANY (ARRAY[...])` として保存する。意味は同じである。

### 既知の問題

- YouTube 字幕取得、字幕ファイルの読み込み、学習画面、単語帳は未実装。仮の保存は `source_type=file` で、ファイルの実体は受け取らない。
- 未定義のパス（例: `GET /api/missing`）は、FastAPI の既定の 404 `{"detail":"Not Found"}` のまま。`NOT_FOUND` の共通形式は、個別の取得 API を入れるときに合わせる。
- この検証用 VM では iptables-legacy の FORWARD が DROP だった。ホストで `iptables-legacy -P FORWARD ACCEPT` にしたあと、コンテナ間通信は通った。通常の Docker ホストではこの操作は不要で、アプリケーションの不具合ではない。

## 2026-11-21 バックエンドの自動テスト（issue #19、`feature/19-backend-pytest`）

`dev` から切ったブランチで、pytest の導入と、`/api/health`・`/api/sources` の自動テストを確認した。

### 確認内容

- `docker compose up -d --build --wait` でイメージを作り直し、3サービスが healthy になる
- `docker compose exec backend pytest` がすべて成功する
- テスト用の DB（`subtitle_learning_test`）が無い状態から、自動で作られ、マイグレーションが当たる
- テストのあと、テスト用の DB にも、開発用の DB にも、テストのデータが残らない

### 結果

成功。

| 確認 | 結果 |
|------|------|
| 1回目の `docker compose exec backend pytest -v`（テスト用の DB が無い状態） | `14 passed, 1 warning`。テスト用の DB が作られ、`alembic_version` は `0001_sources` |
| 1回目のあとのテスト用の DB | `sources` は 0 件（POST で保存した行もロールバックで消えている） |
| 開発用の DB に 1 件入れてから 2 回目を実行 | `14 passed, 1 warning`。開発用の DB は実行前と同じ 1 件のまま。テスト用の DB は 0 件 |
| 確認用に入れた 1 件 | 確認のあとで削除した |

テストの内訳:

| API | テスト |
|-----|--------|
| `GET /api/health` | DB につながるとき 200 と `{"status":"ok","db":"ok"}`。`check_connection` を例外にしたとき 503 と `{"status":"error","db":"error"}` |
| `POST /api/sources` | 前後の空白を除いて 201 で保存。空文字・空白だけ・改行やタブだけは 400 `INVALID_REQUEST` で、保存されない。500 文字ちょうどは 201、501 文字は 400。空白を除いて 500 文字なら 201。`title` なしと、JSON として壊れた本文は 400 `INVALID_REQUEST` |
| `GET /api/sources` | 0 件で `{"items":[]}`。`created_at` をずらした 3 件が新しい順。`created_at` が同じときは `id` の降順 |

### 既知の問題

- pytest の実行時に `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.` が 1 件出る。テストは成功する。issue #19 が `httpx` を指定しているため、この PR では `httpx` のままにした。`httpx2` に替えるかは別途判断する。
- この確認をした Mac では、別のプロジェクトのコンテナが 3000・8000・5432 番ポートを使っていた。`POSTGRES_PORT=55432 BACKEND_PORT=18000 FRONTEND_PORT=13000` を付けて起動した。ファイルは変えておらず、アプリの不具合ではない。

## 2026-11-21 字幕の取り込み API（issue #23、`feature/23-subtitle-import-api`）

`dev` から切ったブランチで、`subtitle_cues` のマイグレーションと、字幕の取り込み・取得の API を確認した。画面は issue #24 で作るため、ここでは API を `curl` で呼んで確認した。

### 確認内容

- `docker compose up -d --build --wait` で起動し、backend の起動ログに `Running upgrade 0001_sources -> 0002_subtitle_cues` が出る
- `docker compose exec backend pytest` がすべて成功する
- 本物の YouTube から英語字幕を取り込める（YouTube への接続は 3 回に抑えた）
- `.srt` / `.vtt` を取り込め、`GET /api/sources/{id}` で字幕が返る
- エラーが設計書の形式で返る
- マイグレーションを戻して、もう一度当てられる

### 結果

成功。

| 確認 | 結果 |
|------|------|
| `docker compose exec backend pytest` | `88 passed, 1 warning`（内訳: health 2、sources 12、取り込み API 22、パーサ 19、YouTube サービス 33） |
| わざとバグを入れたときにテストが失敗するか | 字幕の優先順を逆にすると 2 件、DB の `ON DELETE CASCADE` を外すと 1 件が失敗した。元に戻して成功 |
| レビューを受けて追加した URL のテスト（`/v/ID`、`music.youtube.com`） | 2 件とも成功。プログラムから両方への対応を外すと、この 2 件が失敗した。元に戻して 88 件成功 |
| `POST /api/sources/youtube` `{"url":"https://www.youtube.com/watch?v=jNQXAC9IVRw"}` | HTTP 201。`title` は oEmbed の `Me at the zoo`、`cue_count` は 6 |
| `{"url":"https://youtu.be/dQw4w9WgXcQ"}`（人が付けた字幕と自動生成の字幕の両方がある動画） | HTTP 201。`cue_count` は 61。ログは `language=en generated=False` で、人が付けた字幕を選んだ |
| 存在しない動画 `{"video_id":"AAAAAAAAAAA"}` | HTTP 422 `YOUTUBE_TRANSCRIPT_UNAVAILABLE`、「動画が見つかりません。…」 |
| YouTube 以外の URL `{"url":"https://example.com/x"}` | HTTP 400 `INVALID_REQUEST`。YouTube には接続しない |
| `POST /api/sources/files`（`backend/tests/fixtures/sample.srt`、`sample.vtt`） | どちらも HTTP 201、`cue_count` は 3。`title` と `original_filename` はファイル名 |
| `GET /api/sources/{id}`（sample.srt） | HTTP 200。`cues` は `cue_index` 順に 3 件。タグと `&amp;` は取り除かれている |
| `.txt` のファイル | HTTP 400 `UNSUPPORTED_SUBTITLE_FORMAT` |
| 存在しない ID の `GET /api/sources/{id}` | HTTP 404 `NOT_FOUND` |
| 2MB 弱（2,096,962 バイト、23,811 行）の `.srt` | HTTP 201、約 1.8 秒 |
| `\d subtitle_cues` | 列は設計書 2.2 のとおり。主キー、`(source_id, cue_index)` の一意制約、`end_ms >= start_ms`、`sources(id)` への `ON DELETE CASCADE`、`(source_id, start_ms)` のインデックス |
| `alembic downgrade 0001_sources` のあと `alembic upgrade head` | `0002_subtitle_cues (head)` に戻る |

### 既知の問題

- pytest の実行時に、PR #20 と同じ `StarletteDeprecationWarning`（`httpx2` を勧める警告）が 1 件出る。テストは成功する。
- 2MB の上限は、ファイルを読むときに確かめている。アップロードの本文そのものの大きさは制限していない（Starlette が一時ファイルに受け取る）。
- 確認で取り込んだ 5 件のソース（`Me at the zoo`、`Rick Astley - …`、`sample.srt`、`sample.vtt`、`big.srt`）は、手元の開発用 DB に残っている。最後にマイグレーションを戻して当て直したため、これらの字幕の行は消えている。不要なら `docker compose down -v` で DB ごと作り直せる。
- この確認をした Mac では、別のプロジェクトのコンテナが 3000・8000・5432 番ポートを使っていた。`POSTGRES_PORT=55432 BACKEND_PORT=18000 FRONTEND_PORT=13000` を付けて起動した。

## 2026-11-22 トップ画面の字幕の取り込み（issue #24、`feature/24-top-page-import`）

`dev` から切ったブランチで、トップ画面の URL 入力とファイル選択を確認した。フロントエンドの自動テストは入れていない（`docs/workflow-rules.md` の「テストの方針」で任意）。ブラウザの自動操作は使えなかったため、画面の操作はオーナーが手で行い、結果はバックエンドのログで突き合わせた。

### 確認内容

- 型チェックと、バックエンドの自動テストが通る
- トップ画面に、YouTube の入力欄、ファイルの選択欄、取り込んだ字幕の一覧が出る
- 画面から YouTube の URL を入れると、字幕が保存され、件数とタイトルが出る
- 画面から .srt / .vtt を選ぶと、字幕が保存される
- 画面が呼ぶ API（multipart と JSON）が、CORS を含めて応える。エラーのときも、日本語の `message` が画面に届く

### 結果

| 確認 | 結果 |
|------|------|
| `docker compose exec frontend npx tsc --noEmit` | 成功（エラーなし） |
| `docker compose exec backend pytest` | `88 passed, 1 warning`（バックエンドは変えていない） |
| `GET http://localhost:13000/` の HTML | 「YouTube から学ぶ」「または、字幕ファイルを読み込む」「取り込んだ字幕」、ボタン「字幕を取り込む」「ファイルを取り込む」、ファイル欄の `accept=".srt,.vtt"` がある。仮のフォーム（表示名）は無い |
| 画面から本物の YouTube の URL を取り込む（オーナーが操作） | 成功。動画のタイトルが表示された。ログは `transcript fetched: video_id=8R-sWjGS6GM language=en generated=True cue_count=153` と `201 Created`。人が付けた英語字幕が無い動画で、自動生成の字幕が使われた |
| 同じ動画をもう一度取り込む（オーナーが操作） | 成功。別のソースとして保存された（`id` が異なる） |
| 画面から `backend/tests/fixtures/sample.srt` を取り込む（オーナーが操作） | 成功。ログは `source imported: source_type=file cue_count=3` と `201 Created`。DB はタイトルとファイル名が `sample.srt`、字幕は `1200-3400 Hello, how are you?` / `4000-6500 I'm fine, thank you.` / `7000-8250 See you & take care.`（タグと `&amp;` は取り除かれている） |
| 画面から `backend/tests/fixtures/sample.vtt` を取り込む（オーナーが操作） | 成功。`201 Created`、`cue_count=3`。DB の字幕は `sample.srt` と同じ時刻と本文（ヘッダー、NOTE、STYLE、識別子、位置の指定、`<v>`・`<c>` タグは読み飛ばされている） |
| 画面の YouTube 欄で、取り込めない入力を送る（オーナーが操作） | API は 400 を返した（7 回）。画面に出た文言は記録していない |
| Origin `http://localhost:13000` から `POST /api/sources/files`（`sample.srt`、multipart） | HTTP 201、`cue_count` は 3、`access-control-allow-origin: http://localhost:13000` |
| 同じ Origin から `.txt` を送る | HTTP 400 `UNSUPPORTED_SUBTITLE_FORMAT`。CORS のヘッダーが付き、画面がメッセージを読める |
| 同じ Origin から YouTube 以外の URL | HTTP 400 `INVALID_REQUEST`。CORS のヘッダーが付く |
| `OPTIONS /api/sources/youtube`（`Content-Type` の事前確認） | HTTP 200、`access-control-allow-headers: content-type` |

### 確かめていないこと

- 取り込み中の表示（ボタンが「取り込み中…」になり、押せなくなる）、失敗したときの赤い帯の文言、送る前のファイルの確認（2MB と拡張子）は、画面では確かめていない。

### 既知の問題

- 予期しない例外で 500 が返ると、その応答には CORS のヘッダーが付かない（FastAPI の `ServerErrorMiddleware` が CORS より外側にあるため）。このとき画面には「サーバーに接続できませんでした。…」と出る。#24 の範囲外のため、直していない。
- 画面を開いたまま開発サーバーを作り直すと、ブラウザ側に `ChunkLoadError`（ホットリロード用のファイルの読み込み失敗）が出ることがある。ページを再読み込みすれば直る。開発時だけの動きで、アプリの不具合ではない。
- この確認をした Mac では、別のプロジェクトのコンテナが 3000・8000・5432 番ポートを使っていた。`POSTGRES_PORT=55432 BACKEND_PORT=18000 FRONTEND_PORT=13000 NEXT_PUBLIC_API_BASE_URL=http://localhost:18000 FRONTEND_ORIGIN=http://localhost:13000` を付けて起動した。

## 2026-11-22 学習画面（issue #4、`feature/4-study-screen`）

`dev` から切ったブランチで、学習画面 `/study/{source_id}` を確認した。フロントエンドの自動テストは入れていない（`docs/workflow-rules.md` の「テストの方針」で任意）。ブラウザの自動操作は使えないため、動画の再生とハイライトは、オーナーが画面で確かめ、結果はバックエンドのログで突き合わせた。

### 確認内容

- 型チェックと、バックエンドの自動テストが通る
- 学習画面のページが返り、画面が呼ぶ `GET /api/sources/{id}` が CORS を含めて応える
- 今の行を探す処理、時刻の表示、単語の分け方が、想定どおりに動く
- YouTube の字幕で、再生中の行がハイライトされ、一覧が追従し、行を押すとその位置へ飛ぶ
- ファイルの字幕で、字幕の一覧だけが表示される

### 結果

| 確認 | 結果 |
|------|------|
| `docker compose exec frontend npx tsc --noEmit` | 成功（エラーなし） |
| `docker compose exec backend pytest` | `88 passed, 1 warning`（バックエンドは変えていない） |
| `GET http://localhost:13000/study/{YouTube のソースの id}` | HTTP 200。ヘッダーに「トップへ」、本文に「読み込み中です。」（字幕はブラウザで読み込む） |
| Origin `http://localhost:13000` から `GET /api/sources/{id}`（#24 で取り込んだ YouTube のソース） | HTTP 200、`access-control-allow-origin: http://localhost:13000`。`youtube_video_id` は `8R-sWjGS6GM`、字幕は 153 行 |
| 存在しない ID / UUID でない ID で `GET /api/sources/{id}` | 404 `NOT_FOUND` / 400 `INVALID_REQUEST`。画面はどちらも「この字幕は見つかりませんでした。…」とトップへのリンクを出す |
| 上の 153 行で、前の行の終わりより先に次の行が始まる箇所 | 149 か所。重なったときは後から始まった行を今の行にする（設計書 5.3） |
| `lib/cues.ts` を node で直接呼ぶ（その場で書いた確認用の呼び出し。リポジトリには入れていない） | 行 0〜3000ms と 2000〜5000ms が重なる時刻 2500ms では後の行、行と行の間（5500ms）と終わりの時刻ちょうど（7000ms）では null。`1200` → `00:01`、`3725000` → `1:02:05`。`I'm fine, thank you.` は `I'm` を 1 語とし、句読点と空白は単語に入らない。分けた結果をつなぐと元の本文に戻る |
| 学習画面で YouTube の字幕を再生する（オーナーが操作。#24 で取り込んだ `8R-sWjGS6GM`、153 行） | 成功。再生中のセリフが緑でハイライトされ、字幕一覧が追従した。ログは `GET /api/sources/8c8ada35-…` が `200 OK` |
| 学習画面で字幕の行を押す（オーナーが操作） | 成功。押した行の位置へ飛んで再生された |
| 学習画面で `sample.srt` を開く（オーナーが操作） | 成功。動画は出ず、字幕の一覧だけが表示された。ログは `GET /api/sources/daca5ed7-…` が `200 OK` |

### 確かめていないこと

- 埋め込みでの再生が許可されていない動画のときの表示は確かめていない。

## 2026-11-22 動画プレイヤーの片付け後のタイマー（issue #31、`fix/31-youtube-player-timer`）

PR #29 のレビューで挙がった点を直した。`YoutubePlayer.tsx` の `onReady` が、画面の片付け（useEffect の cleanup）のあとに呼ばれると、再生位置を読むタイマーが止められないまま残ることがあった。

### 確認内容

- 型チェックと、バックエンドの自動テストが通る
- 片付けのあとに `onReady` / `onError` が呼ばれても、タイマーを起動せず、エラーも画面に出さない
- 学習画面のハイライトと、行を押したときの移動が今までどおり動く。トップとの行き来を繰り返しても同じように動く

### 結果

| 確認 | 結果 |
|------|------|
| `docker compose exec frontend npx tsc --noEmit` | 成功（エラーなし） |
| `docker compose exec backend pytest` | `88 passed, 1 warning`（バックエンドは変えていない） |
| `GET http://localhost:13000/study/{YouTube のソースの id}` | HTTP 200 |
| コードの読み合わせ | `onReady` と `onError` の先頭で `cancelled` を見るようにした。片付けで `cancelled = true` になったあとは、タイマーを起動しない。タイマーは `playerRef` ではなく、その effect で作ったプレイヤーを読むので、開発時に画面が二重に作られても、前の effect の処理が次のプレイヤーに触らない |
| 学習画面で YouTube の字幕を再生する（オーナーが操作） | 成功。今のセリフが緑になり、字幕一覧が追従した |
| 学習画面で字幕の行を押す（オーナーが操作） | 成功。押した行の位置へ飛んで再生された |
| 「トップへ」で戻ってから学習画面を開き直す、を繰り返す（オーナーが操作） | 成功。開き直すたびに、ハイライトと行の移動が同じように動いた |

### 確かめていないこと

- 「片付けのあとに `onReady` が届く」状況は、YouTube からの知らせの届く時刻しだいで、手で狙って起こせない。フロントエンドの自動テスト（任意）もないため、直したことはコードの読み合わせで確かめた。

## 2026-11-22 単語の意味の表示（issue #5、`feature/5-word-popup`）

`dev` から切ったブランチで、`GET /api/dictionary` と学習画面の単語ポップアップを確認した。自動テストでは辞書 API に接続しない。動いているバックエンドからは、本物の Free Dictionary API を引いて確かめた。ブラウザの自動操作は使えないため、ポップアップはオーナーが画面で確かめ、結果はバックエンドのログと画面のスクリーンショットで突き合わせた。

### 確認内容

- 型チェックと、バックエンドの自動テストが通る
- 本物の辞書で、意味・品詞・発音記号が返る。見つからない語、英字でない語、`'s` の付いた語が、設計書 3.5 のとおりに扱われる
- 画面が呼ぶ `GET /api/dictionary` が、CORS を含めて応える
- 学習画面で単語を押すと、意味と発音記号が出る。辞書にない単語でも画面が壊れず、メッセージが出る
- ポップアップは「閉じる」と Esc で閉じる。単語を押しても動画の再生位置は変わらない

### 結果

| 確認 | 結果 |
|------|------|
| `docker compose exec frontend npx tsc --noEmit` | 成功（エラーなし） |
| `docker compose exec backend pytest` | `128 passed, 1 warning`（88 件から 40 件増えた。`test_dictionary.py`） |
| `GET /api/dictionary?word=Hello,`（本物の辞書） | HTTP 200。`word` は `hello`、`pronunciation` は `/həˈləʊ/`、品詞は noun・verb・interjection の順、interjection の語釈は 3 件に絞られている |
| `GET /api/dictionary?word=running` | HTTP 200。`/ˈɹʌnɪŋ/`、verb・noun・adjective など |
| `GET /api/dictionary?word=qzxqzx` | HTTP 404 `WORD_NOT_FOUND`「「qzxqzx」の意味は辞書に見つかりませんでした。」。ログは `[WARNING] [dictionary] word not found` |
| `GET /api/dictionary?word=I'm` | HTTP 404 `WORD_NOT_FOUND`。Free Dictionary API には `i'm`・`it's`・`you're`・`can't` が無い（`don't` はある） |
| `GET /api/dictionary?word=world's` / `it's` | HTTP 200。`'s` を外して引き直し、`word` は `world` / `it` |
| `GET /api/dictionary?word=123` | HTTP 400 `INVALID_REQUEST`「英語の単語（英字）だけを調べられます。」。辞書 API は呼ばない |
| Origin `http://localhost:13000` から `GET /api/dictionary?word=qzxqzx` | `access-control-allow-origin: http://localhost:13000`。エラーの `message` を画面が読める |
| `GET http://localhost:13000/study/{YouTube のソースの id}` | HTTP 200 |
| 学習画面（YouTube の字幕）で単語を押す（オーナーが操作） | 成功。意味と発音記号が出た。ログでは画面から 18 回引いて、すべて `200 OK`（`knows`、`We`、`failed`、`capable`、`journey` など） |
| 同じ画面で `Nobody's` を押す（オーナーが操作） | 成功。`nobody's` は辞書に無く（ログは `[WARNING] [dictionary] word not found: word=nobody's`）、`nobody` で引き直して `200 OK` |
| 学習画面（`sample.srt`）で `I'm` を押す（オーナーが操作） | 成功。画面は壊れず、赤い帯で「「i'm」の意味は辞書に見つかりませんでした。」と出た。出てきたセリフ `I'm fine, thank you.`、押せない「単語帳に保存（準備中）」、「閉じる」も表示された（スクリーンショットで確認） |
| ポップアップを「閉じる」と Esc で閉じる。単語を押したときの再生位置（オーナーが操作） | 成功。どちらでも閉じた。単語を押しても再生位置は変わらなかった |

### 確かめていないこと

- 辞書 API が止まっているとき（502）の画面の表示は、自動テストで API の応答だけを確かめた。画面では確かめていない。

### 既知の問題

- `I'm`、`you're`、`can't` などの短縮形は、Free Dictionary API に無いため「見つかりませんでした」になる。`'s` だけは外して引き直す。
- 辞書の応答はキャッシュしていない。同じ単語を押すたびに Free Dictionary API を呼ぶ。

## 2026-11-22 単語帳（issue #6、`feature/6-vocabulary`）

`dev` から切ったブランチで、`vocabulary_items` のマイグレーション、単語帳 API、ポップアップからの保存、単語帳画面を確認した。ブラウザの自動操作は使えないため、画面の操作はオーナーが確かめ、結果はバックエンドのログと DB で突き合わせた。

### 確認内容

- 型チェックと、バックエンドの自動テストが通る
- マイグレーション `0003_vocabulary_items` が開発用の DB に当たり、戻して当て直せる。制約とインデックスが設計書 2.2 のとおり
- 単語帳 API（保存・二重保存・一覧・削除）が、CORS を含めて応える
- 学習画面・単語帳画面のページが返る
- ポップアップから保存すると単語帳に出る。単語帳から削除できる。再読み込みしても残る

### 結果

| 確認 | 結果 |
|------|------|
| `docker compose exec frontend npx tsc --noEmit` | 成功（エラーなし） |
| `docker compose exec backend pytest` | `150 passed, 1 warning`（128 件から 22 件増えた。`test_vocabulary.py`） |
| `docker compose exec backend alembic upgrade head`（開発用の DB） | `0002_subtitle_cues -> 0003_vocabulary_items`。`alembic current` は `0003_vocabulary_items (head)` |
| `alembic downgrade -1` のあと `alembic upgrade head`（表は 0 件のとき） | どちらも成功 |
| psql の `\d vocabulary_items` | `uq_vocabulary_items_word_cue_id`（word, cue_id）、`ix_vocabulary_items_created_at`、`ix_vocabulary_items_word`。`source_id` と `cue_id` の外部キーは、どちらも `ON DELETE SET NULL` |
| Origin `http://localhost:13000` から `POST /api/vocabulary`（`sample.srt` の 1 行目、`word` は `Hello`） | HTTP 201。`word` は `hello` に整えて保存 |
| 同じ内容をもう一度 `POST` | HTTP 200（二重には保存しない）。一覧は 1 件のまま |
| `OPTIONS /api/vocabulary/{id}`（DELETE の事前確認） | HTTP 200、`access-control-allow-methods` に `DELETE` |
| `DELETE /api/vocabulary/{id}` を 2 回 | 1 回目は HTTP 200 `{"status":"deleted",...}`、2 回目は HTTP 404 `NOT_FOUND`。一覧は `{"items":[]}` |
| `GET http://localhost:13000/vocabulary`、`/study/{id}`、`/study/{id}?cue={cue_id}`、`/` | どれも HTTP 200。どの画面にも共通のヘッダー（「トップ」「単語帳」）が出る |

コマンドで保存した 1 件は、確認のあと削除した（開発用の DB の単語帳は 0 件に戻した）。

画面での確認（オーナーが操作）:

| 確認 | 結果 |
|------|------|
| 学習画面で単語を押し、「単語帳に保存」を押す | 成功。「単語帳に保存しました。」と出て、ヘッダーの単語数が 1 増えた。ログは `vocabulary saved: ... word=life` と `201 Created` |
| 同じ単語をもう一度押す | 成功。ボタンが「保存済み」になり、押せなかった |
| ヘッダーの「単語帳」を開く。ページを再読み込みする | 成功。保存した単語が出ていて、再読み込みしても残っていた |
| 単語帳の「開く」 | 成功。出典の学習画面に移り、その行が青の破線で囲まれていた |
| 単語帳の「削除」 | 成功。一覧から消え、ヘッダーの単語数が減った。ログは `vocabulary deleted: ...` と `200 OK` |
| `Nobody's` から保存する | `nobody` で保存された（辞書で引き直した見出しを保存する）。DB には `word=nobody`、字幕行と意味つきで 1 件残っている |

### レビューを受けた修正（2026-11-22）

PR #35 のレビューで、中身の処理が API の入口に書かれていると指摘された（`docs/workflow-rules.md`「コードの書き方」）。保存（単語の整形、出典の確認、二重保存の判定）・一覧・削除を `app/services/vocabulary.py` に移し、入口は値のチェックと commit、結果を返すことだけにした。あわせて、設計書の単語の長さの上限、出典の行と再生中の行が重なったときの見せ方、ヘッダーの件数を取れなかったときの表示を直した。

| 確認 | 結果 |
|------|------|
| `docker compose exec backend pytest` | `155 passed, 1 warning`（services を直接呼ぶテストを 5 件追加。API のテスト 22 件は変えずに通った） |
| `docker compose exec frontend npx tsc --noEmit` | 成功 |
| わざと壊して、ほぼ同時の二重保存のテストが失敗するか（一意制約で弾かれたときに既存の 1 件を返す処理を外す / セーブポイントを外す） | どちらも `test_save_item_returns_existing_when_unique_constraint_hits` が失敗した。確かめたあと元に戻し、155 件が通ることを確かめた |
| 動いているバックエンドで、保存 → 同じ内容をもう一度 → 存在しない字幕行 → 削除 | 201 → 200 → 400 → 200。確認に使った 1 件は削除し、単語帳はオーナーが保存した `nobody` の 1 件だけに戻した |

出典の行と再生中の行が重なったときの見え方と、ヘッダーの件数を取れなかったときの「!」は、画面では確かめていない（CSS と表示の分岐だけの変更）。

最初は、ほぼ同時の二重保存のテストが、差し替えた関数の書き方の誤りで本物の確認を呼んでおり、その処理を通っていなかった。わざと壊しても失敗しなかったことで気づき、テストを直した。

## 2026-11-22 自動生成字幕を一文ずつにまとめる（issue #30、`feature/30-sentence-cues`）

`dev` から切ったブランチで、YouTube の字幕を取り込むときに一文ずつの行にまとめ直す処理を確認した。まとめるのは取り込み時（DB に保存する前）、取り込み済みのソースはそのまま、対象は YouTube の字幕すべて、とオーナーに決めてもらった。

### 確認内容

- バックエンドの自動テストが通る
- まとめる処理のテストが、処理をわざと壊すと失敗する
- 開発用の DB にある自動生成字幕（153 行）をまとめると、語が抜けたり順番が変わったりせず、一文ずつになる
- 動いているバックエンドで YouTube から取り込むと、一文ずつで保存される

### 結果

| 確認 | 結果 |
|------|------|
| `docker compose exec backend pytest` | `169 passed, 1 warning`（まとめる処理のテスト 13 件と、字幕取得がまとめた行を返すテスト 1 件を追加） |
| まとめる処理をわざと壊す（重なりを無視、略語で切る、読点を優先しない、読点で切って残りが長すぎても切る、均等に分けない、行の終了時刻を使わない、行間で切らない、音だけの行をつなげる） | 8 通りすべてで、テストが失敗した。確かめたあと元に戻し、169 件が通ることを確かめた |
| 開発用の DB の自動生成字幕（「小さな積み重ねが…」、153 行）をまとめる | 110 行になった。いちばん長い行は 157 文字。語の並びは元と同じで、開始時刻は昇順 |
| 動いているバックエンドで `POST /api/sources/youtube`（同じ動画） | 201。ログは `transcript fetched: ... generated=True raw_cue_count=153 cue_count=110` |

まとめた例（取り込んだ字幕の先頭）:

| 開始 | 終了 | 本文 |
|------|------|------|
| 0:00.240 | 0:00.588 | Who knows? |
| 0:00.623 | 0:06.439 | Who's the best player in the world ever? |
| 0:03.439 | 0:06.439 | Me. |
| 0:06.560 | 0:07.938 | Nobody's perfect. |
| 0:08.020 | 0:10.062 | We failed too many times. |

確かめるために取り込んだソースは、オーナーが画面で確かめられるように残した（id は `53875941-f2bc-4651-bba9-95498bae831a`）。

最初は、長すぎる文を上限いっぱいで切っていたため、`same.` だけの短い切れ端が残った。切れ端の数を先に決めて、なるべく同じ長さに分けるように直した。また、わざと壊して確かめたときに、読点を優先する処理と、行の元の終了時刻を使う処理を外してもテストが通った。テストの例を足し、その途中で、読点で切ると残りが上限を超えて 3 つに分かれる誤りも見つけて直した。

画面での確認（オーナーが操作。確認用に取り込んだソースの学習画面）:

| 確認 | 結果 |
|------|------|
| 字幕が一文ずつ表示される | 成功 |
| 再生中の行が正しくハイライトされる | 成功 |
| 行を押すとその位置に飛ぶ | 成功 |

## 2026-11-22 単語の日本語の意味（issue #34、`feature/34-japanese-meaning`）

`dev` から切ったブランチで、英和辞書 EJDict を同梱し、単語ポップアップに日本語の意味を出す変更を確認した。データの持ち方（ファイルで同梱）、英英の語釈の扱い（日本語があれば出さない）、英和辞書に無い語の扱い（英英だけ出す）、単語帳に保存する意味（日本語）は、オーナーに決めてもらった。

### 確認内容

- バックエンドの自動テストと、フロントエンドの型チェックが通る
- 辞書の処理をわざと壊すと、テストが失敗する
- 動いているバックエンドで、英和と英英の両方にある語、英和だけにある語、英英だけにある語、どちらにも無い語を引く
- 英和辞書の読み込みにかかる時間とメモリ

### 結果

| 確認 | 結果 |
|------|------|
| `docker compose exec backend pytest` | `183 passed, 1 warning`（英和辞書の実データのテスト 7 件、英和と英英を合わせるテスト 7 件を追加。今ある辞書のテストは、英和辞書を「載っていない」に差し替えて、そのまま通した） |
| `docker compose exec frontend npx tsc --noEmit` | 成功 |
| 辞書の処理をわざと壊す（`『』` を残す、同じ意味を 2 回出す、件数を絞らない、`=X` をそのまま出す、綴り違いを分けない、日本語を返さない、英英辞書の障害で必ず失敗する、日本語だけでは返さない、`'s` を引き直さない） | 9 通りすべてで、テストが失敗した。確かめたあと元に戻し、183 件が通ることを確かめた |
| `Hello,` | 200。`hello`、発音 `/həˈləʊ/`、日本語の意味 2 件（「(電話の応答で)もしもし;…」「こんにちは(やあ,おいなど)という呼びかけ(あいさつ)」） |
| `ran` | 200。日本語の意味「runの過去形」、発音 `/ɹæn/` |
| `I’m` | 200。`i'm`、日本語の意味「I amの短縮形」、発音なし（英英辞書には無い）。これまでは 404 だった |
| `nobody's` | 200。`nobody` で引き直し、日本語の意味 2 件 |
| `selfie` | 200。日本語の意味は空、英英の語釈 2 品詞（画面では英英だけを出す） |
| `qzxqzx` | 404 `WORD_NOT_FOUND` |
| 英和辞書の読み込み | 約 0.35 秒、約 16MB（最初に引いたときに一度だけ） |

最初は、「同じ意味を 2 回出す」ように壊してもテストが通った。例にした `i` は意味が多く、5 件に絞った時点で重なりが切り落とされていたため。意味の少ない `db`（`dB` と `db` が同じ意味）に替えて、失敗することを確かめた。

### レビューを受けた修正（2026-11-22）

PR #38 のレビューで、直さなくてもよい点として 3 つ挙がった。オーナーの指示で、3 つとも直した。

- 要件定義書 FR-004 が「候補: Free Dictionary API」のままで、設計書とずれていた。英和辞書 EJDict と Free Dictionary API の使い分けを書いた
- 綴り違い（`colour` と `color`）のテストが無かった。同じ意味を引けるテストを足した
- 英英辞書が落ちているとき、`world's` で日本語の意味が引けなかった。`'s` 付きの語は英和辞書に無いため、`'s` を外した `world` を英和辞書で引く前にエラーを返していた。英英辞書の通信を止めて、`world` は日本語が出て `world's` は 502 になることを再現してから直した

| 確認 | 結果 |
|------|------|
| `docker compose exec backend pytest` | `186 passed, 1 warning`（3 件追加） |
| わざと壊す（つながらないとすぐ失敗する元の動き、落ちていても 2 回目を呼ぶ、最後に 404 にする） | 3 通りすべてで、テストが失敗した。確かめたあと元に戻し、186 件が通ることを確かめた |

### 画面での確認（オーナーが操作）

一文ずつにまとめた「小さな積み重ねが…」の学習画面で確かめた。結果はバックエンドのログと DB で突き合わせた。

| 確認 | 結果 |
|------|------|
| `perfect` を押す | 成功。日本語の意味が番号付きで出た。ログは `GET /api/dictionary?word=perfect` が `200 OK` |
| 発音記号 | 成功。見出しの横に、これまでどおり発音記号が出た |
| 英和辞書に無い `failed` を押す | 成功。「日本語の意味は見つかりませんでした。英語の説明を出しています。」と英英の語釈が出た。ログは `GET /api/dictionary?word=failed` が `200 OK` |
| 単語を保存し、単語帳を開く | 成功。`many` を保存し、単語帳に日本語の意味（「多くの,たくさんの,多数の」…）で出た。DB の `definition` も日本語。ログは `vocabulary saved: ... word=many` |

### 気づいたこと（この PR では直さない）

この動画の字幕の語を英和辞書と突き合わせると、39 語が載っていなかった。ほとんどが規則どおりの変化形（`friends` `years` `failed` `worked` `comes` `greatest` など）で、日本語の意味が出ず英英だけになる。EJDict は不規則な変化（`ran`）は載せているが、規則どおりの変化は載せていない。語尾を外して元の形で引き直すかは、別の issue で検討する。

## 2026-11-23 ログインと利用者ごとのデータ（issue #37、`feature/37-neon-auth`）

`dev` から切ったブランチで、Neon Auth のログインと、単語帳・取り込んだ動画を利用者ごとに分ける変更を確認した。既存のデータの扱い（マイグレーションで消す）、開発用のログイン省略（置かない）、メール確認（今は無し）は、オーナーに決めてもらった。手元の画面は、オーナーが用意した stg の Neon Auth につないだ（localhost は Neon Auth の側で許可済み）。Auth の URL と Cookie の秘密は `.env` にだけ置き、ここには書かない。

### 確認内容

- バックエンドの自動テストと、フロントエンドの型チェックが通る
- 通行証の確認の処理をわざと壊すと、テストが失敗する
- マイグレーション 0004 を当て、戻し、当て直せる
- 本物の Neon Auth で、登録・ログイン・ログアウトができ、JWT で API が通る
- テスト用のアカウント 2 つで、データが分かれる

### 結果

| 確認 | 結果 |
|------|------|
| `docker compose exec backend pytest` | `230 passed, 1 warning`（ログインのテストを 44 件追加。既存の字幕・単語帳のテストは利用者を付けて通した） |
| `docker compose exec frontend npx tsc --noEmit` | 成功 |
| 通行証の確認と、利用者ごとに分ける処理をわざと壊す（宛先を見ない、`Bearer` 以外の書き方も通す、他人の行も返す など 16 通り） | 16 通りすべてで、テストが失敗した。途中で `Bearer` 以外の書き方を通すように壊してもテストが通ったので、`Token` の書き方で正しい通行証を送るテストを足した。Auth URL が無いときに確かめを止める処理は、外しても PyJWT の側で失敗するためテストでは区別できないが、守りを重ねるために残した |
| 確定の条件を元に戻す（`session.new` / `session.dirty` のときだけ確定する） | 強くしたテストが失敗した（下の「見つけて直したこと」） |
| マイグレーション 0004 | 当てる → 戻す → 当て直す、が成功。開発用の DB の取り込み済みの動画と単語帳は消えた（了承済み） |
| ログインせずに `/` と `/vocabulary` を開く | 307 で `/auth/sign-in` に移る |
| ログインせずに `GET /api/sources` | 401 `UNAUTHORIZED`。`GET /api/health` は 200 |
| テスト用のアカウント 2 つを登録（`@example.com` のダミー） | 200 |
| JWT の中身 | `alg` は `EdDSA`、`kid` あり。`iss` と `aud` は Auth の URL の origin。期限は 900 秒。`sub`・`email`・`name` あり。設計どおり |
| `getSession()` の `session.token` | **JWT ではなくセッション ID だった**（Cookie のキャッシュから返るとき）。API に送ると 401。`/api/auth/token` は JWT を返す。画面はこちらから取るように直した |
| A が字幕ファイルを取り込み、単語を保存 | 201 |
| B が一覧を見る | 動画も単語帳も空（200） |
| B が A の動画の詳細を開く・A の単語を消す | どちらも 404。A の単語は消えていない |
| B が A のセリフ・動画を出典にして保存 | どちらも 400（「出典のセリフが見つかりません。」「出典の動画が見つかりません。」） |
| A が自分の単語を消す | 200 |
| 辞書 | 通行証ありで 200、なしで 401 |
| 読むだけの API しか呼ばない B の `users` の行 | **最初は残っていなかった**（リクエストのたびに作り直されていた）。直したあとは、最初の 1 回で作られ、2 回目は同じ行を使う |
| ログアウト | 200。そのあと `/api/auth/token` は 401、`/` はログイン画面へ |
| ログイン（パスワード違い） | 401 `INVALID_EMAIL_OR_PASSWORD` |
| ログイン | 200。README の手順（`/api/auth/token`）で取った JWT で API が通る |
| 同じメールで登録 | 422 `USER_ALREADY_EXISTS_USE_ANOTHER_EMAIL` |
| 短いパスワードで登録 | 400 `PASSWORD_TOO_SHORT` |
| 画面の SDK で失敗したとき | **例外（`AuthApiError`）を投げ、`result.error` は返らなかった**。元のコードは `error.error.code` に残る。画面はこれを読んで日本語にするように直した。届かないときは `TypeError` |

### 見つけて直したこと

- 画面が API に渡す通行証を `getSession()` の `session.token` から取っていた。`/api/auth/token` から取るように替え、期限の 1 分前までは手元の JWT を使い回す（最初は `authClient.token()` を使ったが、下の「画面での確認」で直した）
- `current_user` が `session.new` / `session.dirty` のときだけ確定していた。新しい利用者の行は `begin_nested` の中で flush 済みで、どちらにも当たらない。条件を付けずに確定するように直した。テストはリクエストのあとに取り消してから確かめる形にし、直す前のコードで失敗することを確かめた
- ログイン画面が SDK の例外をすべて「つながりませんでした」にしていた。元のコードで日本語のメッセージを選ぶように直した

### 画面での確認（オーナーが操作、2026-11-23）

| 確認 | 結果 |
|------|------|
| ログインする | **失敗**。ログインは成功するが、トップ画面からすぐログイン画面に戻された |

画面のサーバーのログでは、ログイン（200）→ `/`（200）→ `/api/auth/token`（200）→ `/auth/sign-in` の順だった。API のログでは `GET /api/vocabulary` が 401 になり、通行証の不正を表す警告が出ていなかった。つまり、画面は `Authorization` を付けずに送っていた。

`@neon/auth` 0.8.2 は、URL に `/token` を含むリクエストを「セッションの取得」とみなす（`deriveBetterAuthMethodFromUrl`）。ブラウザにセッションのキャッシュがあると、`authClient.token()` はネットワークに出ず、キャッシュの `{ session, user }` を返す。そこに `token` は無い。Node で SDK を動かし、先に `getSession()` を呼んでから `token()` を呼ぶと、JWT の無い `{ session, user }` が返ることで再現した。最初に Node で確かめたときはキャッシュが空だったので、見逃していた。

`/api/auth/token` を `fetch` で直接呼ぶように直した。

直したあと、オーナーがもう一度確かめた。

| 確認 | 結果 |
|------|------|
| ログインする | 成功。トップ画面に入れた |
| ログアウトする | 成功。ログイン画面に戻った |
| 2 人目を新規登録する | 成功。ただし、登録するとすぐトップ画面に入り、何も表示されなかった。オーナーはおかしいと思い、戻るボタンで登録画面に戻って同じメールアドレスでもう一度登録し、422（もう登録されている）になった |

Neon Auth は、登録と同時にログインした状態にする（メール確認を無しにしているため）。セキュリティの不具合ではないが、登録できたのか、誰で入っているのかがわかりにくい。また、ログイン中でもログイン画面と登録画面を開けていた。オーナーの判断で、次のように直した。

- 登録のあとはいったんログアウトし、ログイン画面に「登録しました。登録したメールアドレスとパスワードでログインしてください。」と出す
- ログイン中にログイン画面・登録画面を開いたら、トップへ移す。戻るボタンでブラウザが前の画面をそのまま出したときは、読み直して同じ確認をする

| 確認（curl） | 結果 |
|------|------|
| ログイン中に `/auth/sign-in`・`/auth/sign-up` を開く | 307 で `/` に移る |
| ログアウト中に同じ画面を開く | 200 |
| `/auth/sign-in?registered=1` | 「登録しました。」が出る。`registered` が無いときは出ない |
| `docker compose exec frontend npx tsc --noEmit` | 成功 |

直したあと、オーナーがもう一度確かめた。結果は画面のサーバーと API のログ、DB で突き合わせた。

| 確認 | 結果 |
|------|------|
| まだ使っていないメールアドレスで新規登録する | 成功。登録（200）のあとすぐログアウト（200）し、`/auth/sign-in?registered=1` に「登録しました」が出た |
| そのアカウントでログインする | 成功。トップ画面に入れた |
| ログイン中に戻るボタンを押す | 成功。`/auth/sign-in?registered=1` が 307 で `/` に移り、ログイン画面に戻らなかった |
| 字幕ファイルを取り込み、単語を保存する | 成功。`source imported ... cue_count=3`（201）、`vocabulary saved ... word=you`（201）。DB ではこのアカウントだけが動画 1 件・単語 1 件を持つ |
| ログアウトし、別のアカウントでログインする | 成功。そのアカウントの画面では、さきほどの動画も単語も見えなかった |

## 2026-11-23 CI（issue #41、`feature/41-ci`）

`dev` から切ったブランチで、GitHub Actions の CI（`.github/workflows/ci.yml`）を足し、PR #42 で動きを確かめた。

### 確認内容

- CI と同じ条件で、手元でテストとビルドが通る
- PR を出すと CI が走り、通る
- わざと壊すと CI が失敗し、戻すと通る
- 1 回の実行時間（無料枠に収まるか）

### 結果

| 確認 | 結果 |
|------|------|
| まっさらな `python:3.12` と別の `postgres:16` で `pytest`（手元） | `230 passed, 1 warning` |
| まっさらな `node:22-bookworm-slim` で `npm ci` → `tsc --noEmit` → `next build`（手元） | 成功。最初はログイン画面と登録画面でエラーのログが出た（下）。直したあとは 0 件 |
| PR #42 の CI | backend（pytest）・frontend（tsc, build）とも成功。CI の中でも `230 passed, 1 warning` |
| わざと壊したコミット（未ログインを 403 にする、型の誤りを入れる） | backend は `16 failed, 214 passed` で失敗。frontend は型チェックで `error TS2322` などで失敗。PR に失敗が出た |
| 壊したコミットを戻す | 両方とも成功に戻った。戻したあとの中身は、壊す前と差分 0 行 |
| 1 回の実行時間 | backend 約 40 秒、frontend 約 45 秒（同時に走る）。合わせて 2 分弱で、月 2,000 分の無料枠なら 1,000 回以上回せる |

ダミーの設定でビルドすると、成功はするが、ログイン画面と登録画面で Neon Auth のエラーのログが出た。Next.js がビルドのときに画面を前もって作ろうとし、ログイン中かを確かめる処理が Cookie を読もうとしたため。動きは同じ（もともと毎回サーバーで描いていた）だが、CI のログで本物のエラーと見分けにくいので、2 つの画面を `force-dynamic` にした。

## 2026-11-23 stg でのログインの確認（PR #39 のマージ後）

PR #39（issue #37）を `dev` にマージしたあと、stg を確かめた。stg のデータには書き込んでいない（読むだけの操作）。

| 確認 | 結果 |
|------|------|
| ログインせずに `/`・`/vocabulary` を開く（curl） | 307 で `/auth/sign-in` に移る |
| API の `GET /api/health` | 200、`{"status":"ok","db":"ok"}` |
| 通行証なし・不正な通行証で `GET /api/sources`・`GET /api/vocabulary` | 401 `UNAUTHORIZED` |
| CORS の事前確認（stg の画面の住所から、`Authorization` ヘッダー付き） | 許可される住所は stg の画面だけ。`Authorization` を許可している |
| オーナーのアカウントでログインした画面（Claude in Chrome） | トップ画面が出て、エラー表示なし |
| 画面が `/api/auth/token` から取る通行証 | JWT（有効 900 秒） |
| ログイン中に一覧・単語帳・辞書を呼ぶ | どれも 200。動画と単語は 0 件（マイグレーション 0004 で消えた想定どおり）。辞書は日本語の意味が 2 件 |
| オーナーが画面でログインする | 成功 |

新規登録と、2 人のデータが分かれることは、stg にアカウントやデータを作ることになるので試していない（手元では確認済み）。

## 2026-11-23 変化形の単語の日本語の意味（issue #43、`feature/43-inflection`）

`dev` から切ったブランチで、英和辞書にそのままの形で無い変化形を、元の形で引き直す変更を確認した。見せ方（「fail の過去形・過去分詞」と元の形の意味を出す）と、「〜する」だけを「〜した」に変えることは、オーナーと決めた。

### 確認内容

- バックエンドの自動テストと、フロントエンドの型チェックが通る
- 処理をわざと壊すと、テストが失敗する
- #34 の確認で日本語が出なかった語のうち、いくつが出るようになったか
- 学習画面で単語を押し、ポップアップと単語帳を確かめる（Claude in Chrome で手元の画面を操作）

### 結果

| 確認 | 結果 |
|------|------|
| `docker compose exec backend pytest` | `267 passed, 1 warning`（変化形のテストを 37 件追加） |
| `docker compose exec frontend npx tsc --noEmit` | 成功 |
| 処理をわざと壊す（候補の順番を変える、子音の重なりを戻さない、母音も重なりとみなす、「〜した」に変えない、-ing でも変える、動詞を前に出さない、補足の前で判断しない、アポストロフィの語も候補にする、短すぎる元の形も使う、件数を絞らない、dictionary が変化形を引かない、応答に元の形を入れない、そのまま載っていても引き直す） | 13 通りすべてで、テストが失敗した。最初は「母音も重なりとみなす」でテストが通った。例の `agreed` がそもそも同じ文字の重なりにならないためで、`seeing` に替えて失敗することを確かめた |
| #34 の動画（字幕 312 語）で日本語が出なかった 39 語 | 30 語で日本語が出るようになった（`failed` → fail、`friends` → friend、`worked` → work、`remembered` → remember、`slowing` → slow など）。残りの 9 語は、最上級（`strongest`、`greatest`。対象外）、人名（`messi`、`ronaldo`、`cristiano`、`lionel`）、英和辞書に無い語（`anymore`、`hyper`、`footballer`） |
| 学習画面で `failed` を押す | 「**fail** の過去形・過去分詞」と、「失敗した,しくじる;落第した」「不足した,欠けている」「衰える,弱くなる」などが出た。発音記号は `failed` のもの |
| `worked` を押す | 「work の過去形・過去分詞」と、「働く,仕事をした;(…に)取り組む,(…を)勉強した《+at(on)+名》」など動詞の意味が先に出た |
| `friends` を押す | 「friend の複数形・3人称単数」と「〈C〉友人,友だち」など。意味は変えない |
| `running` を押す | 英和辞書にそのままの形で載っている（「走ること」など）ので、引き直さない。元の形の説明も出ない |
| `failed` を単語帳に保存する | 単語帳の意味の 1 行目に「fail の過去形・過去分詞」、その下に日本語の意味が出た |

最初に試したとき、2 つの誤りが見つかって直した。`died` が `dy`（-ied → -y の規則）になったので、`-s` / `-d` を外すだけの候補を先に試すようにした。`worked` で「《複数形で》工場」のような名詞の意味が先に出たので、〈U〉〈C〉の印ではなく、意味の終わり方（う段の音）で動詞を見分けるようにした。

確かめるために、手元のオーナーのアカウントに短い字幕ファイル（`issue43-check.srt`）を取り込み、`failed` を単語帳に保存した。手元の DB だけで、stg には入れていない。

### 画面での確認（オーナーが操作、2026-11-23）

| 確認 | 結果 |
|------|------|
| 手元の学習画面で、変化形の単語（`-ed`、`-s`、`-ing`）を押す | 成功。「〇〇 の過去形・過去分詞」などと、元の形の日本語の意味が出た。「失敗した,しくじる;落第した」のように「〜した」と「〜る」が混ざる出方も、このままでよいとした |

## 2026-11-23 復習カード（issue #45、`feature/45-review`）

`dev` から切ったブランチで、単語帳の単語をカードで復習し、「覚えた / まだ」を記録する変更を確認した。「覚えた / まだ」を記録すること、間隔をあけて出し直す仕組みは入れないことは、オーナーと決めた。

### 確認内容

- マイグレーション 0005 を当て、戻し、当て直せる。既存の単語帳は残る
- バックエンドの自動テストと、フロントエンドの型チェックが通る
- 処理をわざと壊すと、テストが失敗する
- カードの並べ方とセリフの中の単語の分け方（`lib/review.ts`）
- 復習画面を通しで操作する（Claude in Chrome で手元の画面を操作）

### 結果

| 確認 | 結果 |
|------|------|
| マイグレーション 0005 | 当てる → 戻す → 当て直す、が成功。手元の単語帳は消えず、既存の行は `unknown` になった |
| `docker compose exec backend pytest` | `279 passed, 1 warning`（復習の API のテストを 12 件追加） |
| `docker compose exec frontend npx tsc --noEmit` | 成功 |
| 処理をわざと壊す（他人の単語も記録する、確定しない、日時を記録しない、答えを記録しない、unknown も受け付ける、知らない項目を許す、見つからなくても 200） | 7 通りすべてで、テストが失敗した。最初は「確定しない」でテストが通った。記録のあとに一覧の API を呼んでおり、テストでは次のリクエストのログイン確認が確定（commit）していたため。記録のすぐあとに取り消して確かめる順番に直し、失敗することを確かめた |
| `lib/review.ts` を Node で動かす（画面側には自動テストの仕組みがまだ無いため） | 12 項目すべて OK（まだと未回答だけを出す、全部覚えたら全部を出す、元の配列を変えない、並びが毎回変わる、大文字・小文字や ’ を区別しない、単語の途中には当てない など） |
| 復習画面を開く（単語帳 3 語、どれも未回答） | 「1 / 3」と 1 枚目の表（`failed` と、セリフの中で目立たせた failed）が出た |
| 「めくる」 | 裏に発音記号と、保存した意味（「fail の過去形・過去分詞」と日本語の意味）が出た |
| 「めくる」をダブルクリックし、続けてスペース | 答えは記録されず、1 枚目のまま。最初の作りでは、「めくる」のボタンがそのまま「まだ」に入れ替わり、2 度押しで「まだ」が記録されるおそれがあったので、ボタンを作り分け、めくった直後 0.4 秒は答えを受け付けないようにした |
| → で「覚えた」、スペースでめくって ← で「まだ」、もう 1 枚を → で「覚えた」 | 最後に「3 枚中 2 枚を覚えた」と出た。API で、2 語が `known`、1 語が `learning` になり、どれも `last_reviewed_at` が入った |
| 「もう一度」 | 「まだ」にした `friends` だけが「1 / 1」で出た |

確かめるために、手元のオーナーのアカウントの単語帳に `friends` と `studied` を足した（#43 で取り込んだ確認用の字幕 `issue43-check.srt` を出典にした）。手元の DB だけで、stg には入れていない。

### 単語帳の「覚えた」の印（オーナーの判断で追加、2026-11-23）

PR #47 を出したあと、単語帳の画面で「覚えた」単語に印を付けるかをオーナーに聞き、付ける（案 B）に決まった。

| 確認 | 結果 |
|------|------|
| `docker compose exec frontend npx tsc --noEmit` | 成功 |
| 単語帳の画面を開く（Claude in Chrome） | `review_status` が `known` の 3 語に、緑の「覚えた」の印が出た。オーナーが復習画面を試し、`friends` を「まだ」→「覚えた」と答えていた（API のログ `vocabulary reviewed ... result=known`）ので、3 語とも印が付くのが正しい |

### 画面での確認（オーナーが操作、2026-11-23）

| 確認 | 結果 |
|------|------|
| 手元の復習画面でカードをめくり、「まだ」「覚えた」で答える | 成功（API のログで `friends` が learning → known と記録されたことも確かめた） |
| 単語帳の画面の「覚えた」の印 | 成功。「覚えた」にした単語に印が出た |

### レビューを受けた修正（2026-11-23）

PR #47 のレビューで、直さなくてもよい点として 3 つ挙がった。オーナーの指示で、3 つとも直した。

- issue の画面案にあった「カードを押してめくる」ができなかった → めくる前のカードを押すとめくれるようにした
- めくった直後 0.4 秒は答えを受け付けないのに、ボタンは押せる見た目のままだった → その間はボタンを押せない見た目（灰色）にした
- 復習の途中で単語帳に移ると、そのとき付けた「覚えた」の印がまだ出ないことがあった（最後まで答えたときだけ一覧を取り直していた） → 1 枚答えるたびに取り直すようにした

| 確認（Claude in Chrome で手元の画面を操作） | 結果 |
|------|------|
| `docker compose exec frontend npx tsc --noEmit` | 成功 |
| 表のカードの単語を押す・カードの余白を押す | どちらもめくれた |
| めくった直後と 0.6 秒後のボタン | 直後は「まだ」「覚えた」とも押せない、0.6 秒後は押せる |
| 1 枚目（`failed`、覚えた）を「まだ」にし、すぐヘッダーから単語帳へ移る | `failed` の「覚えた」の印が消えていた（ほかの 2 語は印のまま） |
| もう一度復習画面を開く | 「まだ」にした `failed` だけが出た。「覚えた」にして、手元のデータを元の状態（3 語とも `known`）に戻した |


## 2026-11-23 左のメニューと広い画面（issue #48、`feature/48-sidebar-layout`）

`dev` から切ったブランチで、画面の骨組みを左のメニュー（案B）に作り直す変更を確認した。形は、オーナーがモック（Claude の Design 画面）で選んだ。機能の動きは変えていない。

### 確認内容

- フロントエンドの型チェックと、バックエンドの自動テストが通る
- Claude in Chrome で、手元のトップ・学習画面・単語帳・復習を開く（窓の幅は 1083px）
- 狭い幅（約 390px）での見え方（窓の大きさを外から変えられなかったので、ページの中に幅 390px の枠を作り、その中に同じ画面を出して確かめた）

### 結果

| 確認 | 結果 |
|------|------|
| `docker compose exec frontend npx tsc --noEmit` | 成功 |
| `docker compose exec backend pytest` | `279 passed, 1 warning`（バックエンドは変えていない） |
| トップ | 左に開いたメニュー（トップが青）、右に 2 つの取り込みが横に並び、その下に取り込んだ字幕。最初はカードの最小幅 380px で、幅 1083px の窓では縦に積まれたので、340px に下げて横に並ぶようにした |
| 学習画面を開く | 何も覚えていない状態で、メニューは畳んだ形（アイコンだけ）。見出しに「← トップに戻る」 |
| 畳んだメニューの「英」にマウスを乗せる → 押す | 「開く」アイコンに変わり、押すとメニューが開いた |
| 学習画面を読み込み直す | 開いたまま（`sidebar-collapsed:study` = 0）。ほかの画面の状態（`sidebar-collapsed:other`）は別に覚える。確かめたあと畳んで元に戻した |
| 単語帳 | 左のメニューの単語帳が青。「単語帳（3語）」「覚えた 3 語・まだ 0 語」。最初は 1 列で、全カードが一番高いカードに合わせられて下が大きく空いたので、最小幅を 340px に下げて 2 列にした。2 列でカードの高さと「開く」「削除」の位置がそろった |
| 復習 | カードが真ん中に大きく出て、上に進み具合の棒。1 枚「覚えた」で答えると棒が 33% になり「2 / 3」（もともと 3 語とも覚えたなので、中身は変わらない） |
| 狭い幅（約 390px）の単語帳 | 最初は、メニューの帯が 3 段（約 218px）になり、「単語帳」の文字が縦に折り返した。1 段目にアプリ名とログアウト、2 段目にメニューの 3 項目に直し、帯は約 132px になった。1 列のときはカードの高さをそろえないように直した（最初は CSS の書く順番の誤りで効いていなかった） |
| 狭い幅（約 390px）の学習画面 | メニューは上の 2 段。畳んだ状態を覚えていても、狭い幅ではアプリ名を出し、「英」のマークと畳むボタンは出さない |

画面の右下の「N」の丸は、Next.js の開発モードの印で、本番（stg）には出ない。

### レビューを受けた修正（2026-11-23）

PR #50 のレビューで、メニューを開いたまま少し狭い幅にすると、単語帳のカードの下に余白が出ないかを見るように言われた。調べると出ていた。「1 列のときは高さをそろえない」を画面の幅（720px 以下）で判断していたので、窓が 900px ほどでメニューを開いていると、欄は 1 列なのに高さをそろえたままだった。単語帳の欄そのものの幅で判断する（container query、欄が 696px 未満なら高さをそろえない）ように直した。

| 確認（Claude in Chrome。ページの中に指定の幅の枠を作って単語帳を出す。メニューは開いた状態） | 結果 |
|------|------|
| 幅 900px | 1 列、高さはそろえない（222px、222px、350px） |
| 幅 1083px | 2 列、高さをそろえる（3 枚とも 350px） |
| 幅 1440px | 2 列、高さをそろえる（3 枚とも 350px） |
| `docker compose exec frontend npx tsc --noEmit` | 成功 |

### 画面での確認（オーナーが操作、2026-11-23）

手元（http://localhost:13000）で確かめた。スマホの幅は、Chrome の開発者ツールのデバイスモード（iPhone 12 Pro など）で見た。

| 確認 | 結果 |
|------|------|
| トップ・学習画面・単語帳・復習の 4 つの画面の見た目 | 問題なし |
| メニューを開いたり畳んだりする | 問題なし |
| 読み込み直したあとの、メニューの開け閉めの状態 | 問題なし（残った） |
| スマホの幅での表示 | 問題なし（メニューは上の 2 段、文字の折り返しや重なりなし） |
| メニューを開いたまま少し狭くしたときの、単語帳のカードの下の余白 | 問題なし（出なかった） |

## 2026-11-23 字幕のネイティブ寄りのカタカナ（issue #49、`feature/49-katakana`）

`dev` から切ったブランチで、学習画面の字幕に AI（Groq）でカタカナの読みを振る変更を確認した。見せ方（モック）と、20 行ずつまとめて頼むことは、オーナーと決めた。Groq の登録、`.env` の `GROQ_API_KEY` と `GROQ_DAILY_REQUEST_LIMIT=800` はオーナーが用意した（キーの中身は表示していない）。字幕の英文を Groq に送ることも、オーナーが了承した。

### 確認内容

- 実際の Groq で、指示文と答えの形を試す（AI に送る指示を決めるため）
- マイグレーション 0006 を当て、戻し、当て直せる
- バックエンドの自動テストと、フロントエンドの型チェックが通る
- 処理をわざと壊すと、テストが失敗する
- Claude in Chrome で、手元の学習画面のスイッチ、読みの表示、単語を押したときの意味、オフに戻すこと
- オーナーが実際の字幕で、スイッチ、読みの表示、単語の意味、今日の AI 使用回数の表示

### 結果

| 確認 | 結果 |
|------|------|
| `GET /models`（Groq） | gpt-oss のモデル名は `openai/gpt-oss-120b`。設計書の既定 `gpt-oss-120b` のままでは 404 になるので、既定を直した |
| 最初の指示文（決まりなし）で 7 行 | 678 トークン。読みは辞書の読みのまま（「メイク ア ビッグ」）で、誤りもあった（「フェイリッド」「ケッツ」） |
| つながりの決まりと例を足した指示文で 7 行 | 1,887 トークン。「メイカ」「フェイウド」「ラニン」「ン ケプ」とつながりが出た。答えが `{"lines": [...]}` でなく配列だけで返ることがあり、読みに「.」「(ト)」が付くことがあった。どちらも読めるように・外すようにした |
| 同じ指示文で 20 行 | 2,011 トークン、4.3 秒。20 行とも本文に合った。ただ、後ろの行ほど辞書の読みに戻り、例の "don't know" につられて "Don't be" →「ドンノウ ビ」とする誤りがあった |
| 考える量を medium にして 20 行 | Groq が `json_validate_failed`（400）で弾いた（JSON の形を崩した）。low のままにした |
| 例を直した指示文（low）で 20 行 | 2,072 トークン、3.0 秒。20 行とも本文に合った。「レミ」「ギミ」「ゲラウ」「プリッ」「サンキュ」と、前の誤りが直った。「Did you」→「ディド ユ」のように辞書寄りの所は残る |
| マイグレーション 0006 | 当てる → 戻す → 当て直す、が成功 |
| `docker compose exec backend pytest` | `321 passed, 1 warning`（カタカナと AI の使用回数のテストを 42 件追加） |
| `docker compose exec frontend npx tsc --noEmit` | 成功 |
| 処理をわざと壊す（保存済みでも AI を呼ぶ、回数を数えない、上限の比較を 1 つずらす、単語の切れ目を見ない、他人のソースも使える、読みの記号を外さない、20 行の上限を見ない、確定しない、トークンを足さない、キーが無くても呼ぶ、考える量を下げない、改行を空白とみなさない） | 12 通りすべてで、テストが失敗した |
| テストで見つけた誤り | AI が "failed" を "fail" と書き換えても、"fail" が本文の一部として見つかり、単語の途中で区切っていた。まとまりの始めと終わりが単語の切れ目にあるときだけ合うとみなすように直した |
| 学習画面でスイッチをオン（最初） | 「AI のサービスにつながりませんでした」。動いているコンテナのモデル名が古い既定（`gpt-oss-120b`）のままで、Groq が 404 を返していた。バックエンドを起動し直して直った。失敗した分は、回数にも保存にも残っていなかった |
| 起動し直してから、もう一度開く | スイッチのオンを覚えていた。3 行の読みが英文の上に振られ、「今日の AI 使用: 1 / 800 回」。最初は読みが 1 文字ずつ広がって読みにくかったので、真ん中に寄せた（`ruby-align: center`） |
| 読みの上から単語（`studied`）を押す | 意味のポップアップが出た |
| スイッチをオフ | 読みと注意書きが消え、オフも覚えた（`katakana-on` = 0） |
| オーナーが実際の字幕で確認（2026-11-23） | スイッチで読みを出したり消したりできること、読みが表示されること、単語を押すと意味が出ること、「今日の AI 使用: n / 800 回」が出ることを、すべて確かめた |

1 分の上限（8,000 トークン）は 20 行で 1 分に 3〜4 回。1 日の上限（20 万トークン）なら約 2,000 行（130 行の動画で約 15 本）作れる見込み。

## 2026-11-23 字幕の一文ごとの日本語訳（issue #52、`feature/52-translation`）

`dev` から切ったブランチで、学習画面の字幕に AI（Groq）で一文ごとの日本語訳を出す変更を確認した。見せ方（モック）と、カタカナとは別に頼むことは、オーナーと決めた。Groq のキーは #49 で用意したものを使った（キーの中身は表示していない）。字幕の英文を Groq に送ることは、#49 でオーナーが了承済み。

### 確認内容

- 実際の Groq で、指示文と答えの形を試す
- マイグレーション 0007 を当て、戻し、当て直せる
- バックエンドの自動テストと、フロントエンドの型チェックが通る
- 処理をわざと壊すと、テストが失敗する
- Claude in Chrome で、手元の学習画面の「日本語訳」のスイッチ、訳の表示、カタカナとの同時表示、単語を押したときの意味、オフに戻すこと

### 結果

| 確認 | 結果 |
|------|------|
| 最初の指示文で 20 行（自分で用意した英文。前後に文脈を 1 行ずつ） | 1,799 トークン、3.1 秒。20 行とも自然な訳が返った。ただ、2 行にまたがる文で、前の行に次の行の分まで訳を入れ、同じ意味が 2 行に出た |
| 「次の行の分は次の行に残す」を足した指示文で同じ 20 行 | 1,730 トークン、2.9 秒。2 行にまたがる文も、行ごとに分かれた（「ある日、友達が『たった一つの番組を」と「毎晩見て、言っていることを真似してみたら？」と言いました。」） |
| マイグレーション 0007 | 当てる → 戻す → 当て直す、が成功 |
| `docker compose exec backend pytest` | `354 passed, 1 warning`（日本語訳のテストを 31 件、ログインのテストに 2 件追加） |
| `docker compose exec frontend npx tsc --noEmit` | 成功 |
| 処理をわざと壊す（保存済みでも AI を呼ぶ、回数を数えない、確定しない、トークンを足さない、20 行の上限を見ない、上限の比較を 1 つずらす、日本語かを確かめない、文脈を送らない、キーが無くても呼ぶ、改行を空白にしない、長さを切らない、他人のソースも使える） | 12 通りすべてで、テストが失敗した |
| 学習画面で「日本語訳」をオン（カタカナもオンのまま） | 3 行の訳が英文の下に出て、上のカタカナと 3 段で並んだ。注意書きは「読みと訳は AI が作った目安です。」に変わり、「今日の AI 使用: 2 / 800 回」（訳で 1 回増えた） |
| カタカナをオフ | 読みが消え、訳だけが残った。注意書きは「訳は AI が作った目安です。」 |
| 訳が出ている状態で単語（`failed`）を押す | 意味のポップアップが出た |
| 再読み込み | 日本語訳のオンを覚えていた。訳は保存済みから出て、使用回数は 2 回のまま（AI を呼ばなかった） |
| 「日本語訳」をオフ | 訳と注意書きが消えた |
| ブラウザのコンソール | エラーなし |
| オーナーが手元の学習画面で確認（2026-11-23） | 「日本語訳」のスイッチのオンとオフで、訳が出たり消えたりすることを確かめた |

確かめたあと、カタカナのスイッチは確かめる前と同じオンに戻した。

訳は 20 行で約 1,800 トークンで、カタカナ（約 2,100）と同じくらい。両方オンにすると 1 日の上限（20 万トークン）で約 1,000 行ずつ作れる見込み。

## 2026-11-24 stg・本番での YouTube の字幕の取り込み（issue #54、`feature/54-supadata`）

stg（Render）で YouTube の動画（`8R-sWjGS6GM`）を取り込もうとすると、「YouTube への接続が一時的に制限されています」と出た（オーナーが確認）。YouTube が、クラウドのサーバーの IP からの字幕の取得を断っているため。断られたときだけ Supadata に頼む変更を、`dev` から切ったブランチで確認した。Supadata のキーはオーナーが発行して手元の `.env` に入れた（キーの中身は表示していない）。

### 確認内容

- 実装の前に、Supadata で字幕が取れるか、答えの形を試す
- 新しい処理で、Supadata から取った字幕が一文ずつにまとまるか
- バックエンドの自動テストが通る
- 処理をわざと壊すと、テストが失敗する

### 結果

| 確認 | 結果 |
|------|------|
| 実装の前に、`GET /v1/transcript`（`lang=en`、`mode=native`）で `8R-sWjGS6GM` を取る | HTTP 200、5.2 秒。`lang=en`、`availableLangs=["en"]`。153 行、行ごとに `offset` と `duration`（ミリ秒）が付いていた。行数は `youtube-transcript-api` で取ったときと同じ |
| 新しい処理（`_fetch_with_supadata`）で同じ動画を取る | 153 行が 110 行の文にまとまった（YouTube から直接取ったときと同じ。issue #30）。ログは `transcript fetched: video_id=8R-sWjGS6GM via=supadata language=en raw_cue_count=153 cue_count=110` |
| `docker compose exec backend pytest` | `375 passed, 1 warning`（Supadata のテストを 21 件追加） |
| 処理をわざと壊す（`mode=auto` にする、`lang` を変える、英語かを確かめない、キーが無くても呼ぶ、ほかのエラーでも頼む、429 をすべて回数切れにする、206・404・403 を見分けない、202 で待たない、job の失敗を見ない、60 秒で諦めない、ミリ秒を秒に直さない、待ち時間を付けない、真偽値を時刻として受け取る） | 15 通りすべてで、テストが失敗した |

Supadata は、実装前の試しで 1 回、テストのつまずき（下記）で 1 回、新しい処理の確認で 1 回、合わせて 3 回使った（月 100 回のうち）。

最初にテストを走らせたとき、既存のテストが手元の `.env` の本物のキーで Supadata を 1 回呼んでいた。テストでは必ずキーを空にするよう `conftest.py` を直した。

レビューの指摘を受け、Supadata で字幕がまったく無い動画（206）の文を「この動画には字幕がありません。字幕ファイルを読み込んでください。」に分けた。直したあとも `375 passed, 1 warning`。

stg での確認は、マージして Render の環境変数に `SUPADATA_API_KEY` を入れたあとに行う。

### stg での確認（2026-11-24、PR #55 のマージ後）

オーナーが Render の環境変数に `SUPADATA_API_KEY` を入れたあと、Claude in Chrome で確かめた（キーの値は伏せ字のまま見て、表示していない）。

| 確認 | 結果 |
|------|------|
| Render の `pbl-individual-api-stg` | 最新のデプロイは `e8e524d`（PR #55 のマージ）で Live。環境変数に `SUPADATA_API_KEY` がある |
| 1 回目にキーを入れたとき | Environment Variables ではなく Secret Files（ファイルを置く機能）に入っていて、API はキーを読めず、「接続が一時的に制限されています」のままだった。Environment Variables に入れ直して直った |
| stg で `https://www.youtube.com/watch?v=8R-sWjGS6GM` を取り込む | 「110件の字幕を保存しました（小さな積み重ねが大きな結果を生む│モチベーション動画）」と出た。学習画面が開き、動画と 110 行の字幕が並んだ |
| Render のログ | `transcript blocked: video_id=8R-sWjGS6GM reason=RequestBlocked` のあと、4 秒後に `transcript fetched: video_id=8R-sWjGS6GM via=supadata ...`。YouTube に断られ、Supadata で取れた |

Supadata は、この確認で 1 回使い、合わせて 4 回（月 100 回のうち）。


## 2026-11-29 カタカナ読みで英文が崩れないこと（issue #57、`fix/57-kana-layout`）

`dev` から切ったブランチで、カタカナ読みを `<ruby>` から英文に重ねた別の層に置く形に変えたことを確認した。見せ方は、オーナーがモックを見て決めた（読みは英語の上、折り返しても読み・英文・読み・英文の順）。読みは手元の DB に保存済みのものを使い、確認のために AI は呼んでいない（今日の AI 使用は 0 回のまま）。

### 確認内容

- フロントエンドの自動テスト、型チェック、バックエンドの自動テストが通る
- 処理をわざと壊すと、テストが失敗する
- Claude in Chrome で、手元の学習画面（`issue43-check.srt`、カタカナと日本語訳をオン）の見え方を、広い幅と狭い幅で確かめる

### 結果

| 確認 | 結果 |
|------|------|
| `cd frontend && npm test` | `11 passed`（`katakana.test.ts` 8 件、`CueList.test.tsx` 3 件） |
| `npx tsc --noEmit` | 成功 |
| `docker compose exec backend pytest` | `375 passed, 1 warning`（バックエンドは変えていない） |
| 処理をわざと壊す（右端から左へ戻さない、重なりを右へ押さない、詰めない、区切りの数を確かめない、行ごとに分けない、`<ruby>` の頃の形に戻す） | 6 通りすべてで、テストが失敗した（最初は 2 通りでテストが通ってしまったので、テストを足した） |
| 広い幅（1300px）で 3 行の字幕を見る | 読みがまとまりの真上に並び、英文の字の間隔はカタカナがオフのときと同じ。3 行とも行の高さがそろっていた。英文の下に日本語訳が出ていた |
| 狭い幅（約 500px）で見る | 「I studied English and stopped playing / games.」が 2 行に折り返し、2 行目の「games.」の上に「ゲームズ」が出た。行の間隔は 1 行目と同じ |
| 開発者ツールで 1 行の読みをわざと長くし（「ワンハンドレッドパーセント」を 3 つ足す）、幅を変えて置き直す | 英文はそのままで、その行の読みだけが横に詰まり、欄の中に収まった。読みどうしは重ならなかった |
| 英文にマウスを置く | そのまとまりに点線の下線が出て、上の読みの色が濃くなった（最初は背景色にしたが、単語ボタンと普通の文字で塗りの高さがそろわず、まだらに見えたので下線にした） |
| 読みの付いた単語（`worked`）を押す | 意味のポップアップが出た。Esc で閉じた |

| PR のあと、スクショの動画（`8R-sWjGS6GM`、110 行）を手元に取り込み、カタカナと日本語訳をオンにして 01:22 の行を見る | 「it 100%,」のあとは空かず、英文の間隔はオフのときと同じ。長い読み（ワンハンドレッドパーセント）は隣とぶつからずに収まった。ただ、最後の「want.」の「.」だけが次の行に落ちていた（直す前のスクショの「anymore」のあとの「.」と同じ）。単語ボタンと後ろの句読点のあいだで折り返していたので、空白で区切った 1 語の途中では折り返さないようにした（`.kana-word` に `white-space: nowrap`）。読み込み直すと「want.」がまとめて次の行に移り、その上に「ワント」が出た |

| オーナーが手元の学習画面で確認（2026-11-29、`want.` の修正のあと） | 動きを確かめ、問題なかった |

読みと訳を作るのに、AI を 5 回ほど使った（途中で 1 分の上限に当たり、待ってから続きを作った）。

## 2026-11-29 単語帳と復習が空のときの案内（issue #59、`feature/59-empty-state`）

`dev` から切ったブランチで、単語帳と復習が空のときの案内を、手順と緑のボタンのある形（モックの案A。オーナーが選んだ）に変えたことを確認した。

### 確認内容

- フロントエンドの自動テストと型チェックが通る
- 処理をわざと壊すと、テストが失敗する
- Claude in Chrome で、手元の単語帳と復習の画面を見る。手元の単語帳には 3 語あるので、確認の間だけ、手元のコードで一覧を空にした（`VocabularyProvider` で取った一覧を捨てる 1 行。確認のあと元に戻し、コミットには入れていない。DB の単語は消していない）

### 結果

| 確認 | 結果 |
|------|------|
| `cd frontend && npm test` | `16 passed`（`EmptyState.test.tsx` を 5 件追加） |
| `npx tsc --noEmit` | 成功 |
| 処理をわざと壊す（ボタンの見た目を外す、行き先をトップ以外にする、読み込み中も案内を出す、単語があっても案内を出す、復習で単語があっても案内を出す、手順を 1 つ隠す） | 6 通りすべてで、テストが失敗した |
| 広い幅（1300px）で単語帳を開く | 「単語帳（0語）」の下に、本の絵、「単語帳はまだ空です」、説明、手順 3 枚（横並び）、緑の「トップで字幕を選ぶ」が真ん中に並んだ |
| 広い幅で復習を開く | カードの絵、「復習する単語がまだありません」、同じ手順と緑のボタンが出た。見出し「復習」が単語帳の見出しより小さかったので、同じ大きさ（1.3rem）にそろえた |
| 案内の幅を 320px にする（スマホの幅の代わりに、開発者ツールで幅を指定） | 最初は手順の 3 枚が横に並んだまま枠からはみ出した。列の幅を枠に合わせる指定を足すと、3 枚が縦に並び、ボタンも枠の中に収まった |
| 「トップで字幕を選ぶ」を押す | トップ（`/`）に移った |
| 一覧を空にするコードを戻し、単語帳を開く | これまでどおり 3 語のカードが並び、空の案内は出なかった |
| オーナーの確認（2026-11-29） | 確かめ、問題なかった |

レビューの任意の指摘を受け、一覧を取れなかったときは空の案内を出さず理由を出すことのテストを足し、テストの後片付けで読み込み中とエラーの状態も元に戻すようにした。`npm test` は `17 passed`。一覧を取れなかったときも案内を出すようにわざと壊すと、足したテストが失敗した。

## 2026-11-29 トップの取り込みカード（issue #61、`feature/61-import-cards`）

`dev` から切ったブランチで、トップの取り込みの 2 枚のカードを作り直したことを確認した。見せ方は、オーナーがモックで決めた（2 枚のカードのまま、見出しを 1 段にして地の色のない印を付け、ファイルは点線の枠に「ここにファイルをドロップ」と「ファイルを選ぶ」ボタン）。

### 確認内容

- フロントエンドの自動テストと型チェックが通る
- 処理をわざと壊すと、テストが失敗する
- Claude in Chrome で、手元のトップ画面を見る。ファイルを選ぶ画面は自動では操作できないので、ブラウザの中で作ったファイルを枠にドロップする操作をスクリプトで起こした。取り込み（送信）はしていない（手元の一覧を増やさないため。取り込みの流れは自動テストで確かめた）

### 結果

| 確認 | 結果 |
|------|------|
| `cd frontend && npm test` | `32 passed`（`ImportForms.test.tsx` を 15 件追加） |
| `npx tsc --noEmit` | 成功 |
| 処理をわざと壊す（選んだときに確かめない、取り込み中もドロップを受け付ける、ドラッグ中の表示をしない、エラーでも取り込める、成功しても元に戻さない、1 KB 未満を 0 KB と出す、「ファイルを選ぶ」で選ぶ画面を開かない） | 7 通りすべてで、テストが失敗した |
| 広い幅（1300px）でトップを開く | 2 枚が横に並び、見出しは「YouTube の動画から」「字幕ファイルから」の 1 段。左に赤い YouTube のマークと青いファイルの絵（地の色なし）。2 枚の高さと、取り込むボタンの位置がそろった。説明文と「または動画 ID」は出ていない |
| 枠の上にドラッグする | 枠が青くなり、「ここで離すと選べます」に変わった |
| `Friends_S01E01.en.ass`（51 KB）をドロップする | 枠が赤くなり、名前、「51 KB」、「対応していない形式です。.srt または .vtt のファイルを選んでください。」、「選び直す」が出た。「ファイルを取り込む」は押せないまま |
| `Friends_S01E01.en.srt`（54 KB）をドロップする | 枠が緑になり、名前、「54 KB」、「選び直す」が出た。エラーは消え、「ファイルを取り込む」が緑で押せるようになった |
| カードの並びの幅を 340px にする（スマホの幅の代わりに、開発者ツールで幅を指定） | 2 枚が縦に積まれ、どちらも幅 340px で、横にはみ出さなかった |

## 2026-11-29 アプリのアイコン（issue #62、`feature/62-app-icon`）

`dev` から切ったブランチで、アプリのアイコン（ヘッドホンをしたクマ）を、ブラウザのタブ、ホーム画面への追加、ヘッダーとメニューに出したことを確認した。絵柄は、オーナーがモックの候補（記号 12 案、キャラクター 8 案、クマ 10 案）から選んだ。

### 確認内容

- フロントエンドの自動テストと型チェック、本番用のビルドが通る
- 処理をわざと壊すと、テストが失敗する
- 手元の画面がアイコンのファイルを指し、そのファイルがログインなしで返る
- Claude in Chrome で、手元のトップ画面のメニュー（開いた状態・畳んだ状態・狭い幅）を見る
- ログアウトしたときのヘッダーは、手元のログインを切らないよう画面では見ず、自動テストで確かめた

### 結果

| 確認 | 結果 |
|------|------|
| `cd frontend && npm test` | `37 passed`（`AppMark.test.tsx` を 5 件追加） |
| `npx tsc --noEmit` | 成功 |
| `npx next build`（CI と同じダミーの値。手元の開発サーバーと `.next` を共有しているので、コピーした場所で実行） | 成功。`/icon.svg` と `/apple-icon.png` が作られた |
| `docker compose exec backend pytest` | `375 passed, 1 warning`（バックエンドは変えていない） |
| 処理をわざと壊す（マークの目の位置を変える、`icon.svg` のヘッドホンの色だけ変える、メニューのマークを外す、畳んだボタンを「英」に戻す、ログイン前のヘッダーのマークを外す） | 5 通りすべてで、テストが失敗した |
| ログイン画面の HTML を見る | `favicon.ico`（48x48）、`icon.svg`、`apple-touch-icon`（`apple-icon.png`、180x180）の 3 つの指定が出た |
| ログインなしで 3 つのファイルを取る | 最初は `icon.svg` と `apple-icon.png` が 307（ログイン画面へ転送）だった。`proxy.ts` で確かめない対象に足し、3 つとも 200 で返るようになった。`/vocabulary` はこれまでどおり 307 |
| `apple-icon.png` を開く | 白い地の真ん中にクマがあり、周りに余白がある |
| 広い幅（1300px）でメニューを畳んだ状態 | 左上に、地の色のないクマが出た |
| メニューを開いた状態 | アプリ名の左にクマが並び、名前は 1 行に収まった（幅 190px にちょうど収まる） |
| 幅 420px | 上の帯の 1 段目に、クマとアプリ名とログアウトが並んだ |

ブラウザのタブに実際に出る見た目と、スマホのホーム画面への追加は、Claude in Chrome では写せない。stg に入ったあと、オーナーが確かめる（ブラウザの保存が古いと変わらないことがあるので、再読み込みも試す）。

## 2026-12-06 YouTube の別の断られ方でも Supadata に頼む（issue #66、`fix/66-youtube-request-failed`）

`dev` から切ったブランチで、YouTube が `YouTubeRequestFailed` で断ったときも Supadata に頼むようにしたことを、自動テストで確認した。

### きっかけ

2026-12-06 0:22（日本時間）、本番で `https://www.youtube.com/watch?v=8R-sWjGS6GM` を取り込むと失敗した（オーナーの確認）。本番 API のログは `transcript unavailable: video_id=8R-sWjGS6GM reason=YouTubeRequestFailed` で、`via=supadata` が無く、Supadata は呼ばれていなかった。

### 結果

| 確認 | 結果 |
|------|------|
| `docker compose exec backend pytest` | `381 passed, 1 warning`（`test_supadata.py` に 7 件追加、重なった 1 件を新しいテストにまとめた） |
| `YouTubeRequestFailed` で、キーがあるとき | Supadata が 1 回呼ばれ、字幕が一文ずつの行で返る |
| `YouTubeRequestFailed` で、キーが無いとき | Supadata を呼ばず、これまでと同じ「YouTube から字幕を取得できませんでした。…」が出る |
| 動画が無い・字幕が無効・英語の字幕が無い・再生の制限・通信そのものの失敗 | これまでどおり Supadata を呼ばない |
| 処理をわざと壊す（`RequestBlocked` だけに戻す、キーが無いときの文を「一時的に制限」にする、通信の失敗でも Supadata に頼む） | 3 通りすべてで、テストが失敗した |
| 処理をわざと壊す（英語の字幕が無いときと再生の制限でも Supadata に頼む） | 足した 2 件のテストが失敗した |

手元は家庭の回線なので YouTube に断られず、画面からはこの道を通せない。上の動画を取り込み、ログに `via=supadata` が出ることは、stg では `dev` にマージしたあと、本番では `dev` から `main` へのリリースのあとに確かめる。

### stg での取り込み（修正前のコード）

2026-12-06 1:54（日本時間）、オーナーが stg で上の動画を取り込み、110 行の字幕が保存された。この時点で PR #67 はマージしておらず、stg の API は修正前のコードだった。stg の API（Render の `pbl-individual-api-stg`）のログは次のとおり。

```
transcript blocked: video_id=8R-sWjGS6GM reason=IpBlocked
transcript fetched: video_id=8R-sWjGS6GM via=supadata language=en raw_cue_count=153 cue_count=110
```

`IpBlocked` は `RequestBlocked` の一種で、修正前から Supadata に頼んでいた断られ方である。stg で Supadata のキーと仕組みが働くことは確かめられたが、今回直した `YouTubeRequestFailed` の道は通っていない。この断られ方が起きるかは YouTube 次第で、わざと起こせないので、自動テストで確かめたことをもって代える。

## 2026-12-06 学習画面の字幕の欄の上まわり（issue #68、`feature/68-study-notices`）

`dev` から切ったブランチで、AI の注意書きと操作説明をやめ、使用回数を小さくし、混み合いの待ちをエラーと分けたことを、自動テストで確認した。

### 結果

| 確認 | 結果 |
|------|------|
| `npx tsc --noEmit` | エラーなし |
| `npx vitest run` | `44 passed`（7 件追加） |
| AI が混み合ったとき（`AI_RATE_LIMITED`） | 待ちになり、エラーの文（赤い帯）は出ない。15 秒後に頼み直して、待ちが消える |
| 本当に失敗したとき（`AI_QUOTA_EXCEEDED`） | 待ちにせず、エラーの文が出る |
| 読みと訳の両方が待っているとき | 「AI が混み合っているので、少し待っています…」は 1 行にだけ 1 つ出る（`role="status"`）。その行の「作っています…」は出さない |
| AI の回数 | `AI 12/800` と出し、読み上げには「今日の AI 使用: 12 / 800 回」を渡す。639 回はふつう、640 回（8 割）で琥珀色、800 回で赤 |
| 処理をわざと壊す（待ちでもエラーの文を出す、待っている行にも「作っています…」を出す、色を変える基準を 9 割にする、待ちを `role="alert"` にする） | 4 通りすべてで、テストが失敗した |

学習画面はログインが要るので、PC とスマホの幅での見た目は、オーナーに確かめてもらう。

## 2026-12-06 本番の自動デプロイの設定（#8、`docs/8-release-template`）

#8 の完了条件「`main` にマージすると本番の URL で最新版が見られる」を確かめるための下調べ。

### 結果

| 確認 | 結果 |
|------|------|
| Render の本番の API（`pbl-individual-api-prod`）の設定 | ブランチは `main`、Auto-Deploy は「On Commit」（管理画面の Settings で確認） |
| Render の本番のデプロイの記録 | 4 回とも、リリース PR #65 のマージのコミット（`bfbdc7f`）。最初は「First Deploy」で、`main` への push で動いたものはまだ無い（サービスを作ったのが #65 のマージのあとだったため） |
| `dev` → stg | PR #67・#69 のマージで、stg に自動で入った（stg の Render のログと画面で確認） |

`main` への push で本番に自動で入ることは、次のリリース PR のマージで確かめる。Vercel の本番（`pbl-individual-prod`）のブランチの設定は、管理画面ではまだ見ていない。

## 2026-12-06〜07 E2E（issue #40、`feature/40-e2e`）

### 確認内容

- 字幕を消す API（`DELETE /api/sources/{source_id}`）の自動テスト
- E2E が、ログインの値が無いときにスキップになること
- E2E が、ログインできないときに失敗すること（stg を相手に、無いアカウントで 1 回だけ試した）
- オーナーが stg に E2E 専用のアカウントを作り、GitHub Secrets に入れたあと（2026-12-07）、PR #71 の GitHub Actions で流れが最後まで通ること
- 単語帳への保存をわざと止めると、E2E が失敗すること

### 結果

| 確認 | 結果 |
|------|------|
| `docker compose exec backend pytest` | `386 passed, 1 warning`（5 件追加） |
| 削除の処理をわざと壊す（消さずに成功を返す／他人のソースも消す） | どちらも `test_sources.py` が 1 件失敗する |
| `cd e2e && npx tsc --noEmit` | 通る |
| `npx playwright test`（`E2E_USER_EMAIL` / `E2E_USER_PASSWORD` なし） | `1 skipped`。CI では「E2E をスキップ」の notice を出して、ブラウザの用意もしない |
| 同じく、存在しないアカウントの値を渡して stg を相手に | 3 秒ほどで失敗。理由は「ログインできませんでした: メールアドレスかパスワードが違います。」 |
| Secrets を入れたあとの CI（stg） | `1 passed`（14.5 秒）。ログイン → 取り込み → 学習画面 → `window` の意味 → 保存 → 単語帳、のすべてが通った |
| テストの中で `POST /api/vocabulary` を止める（一時的なコミット。確かめたあと revert） | 「単語帳に保存する」の段で、保存の応答を 2 分待って失敗（`1 failed`、2.2 分） |

### 途中で直したこと

- 最初の Secrets では「メールアドレスかパスワードが違います」で失敗した。登録したときのパスワードが控えと違っていたとみられ、オーナーが別のメールアドレスで登録し直して通った。テストでは、値の前後の空白を外して使うようにした
- ログインのあと、取り込みは成功（201）したのに、成功の帯が見つからずに失敗した。失敗したときの画面の写真で、帯も新しい行の印も無いことを確かめた。画面（`AppShell`）は、ログインの情報を読み終えるとメニュー付きの形に組み直し、そのとき中の画面の状態が消える。E2E は人より速く、読み終わる前に取り込んでいた。左のメニュー（ログアウト）が出てから操作するようにして通った。アプリ側の動き（読み込みが遅いと、早く操作した結果が消える）は、この PR では直していない

### 既知の問題・残っていること

- 字幕を消す API は、この PR が `dev` に入って stg にデプロイされるまで、stg に無い。それまでの回では、取り込んだ字幕は消せず（405）、警告だけを残して続ける。2026-12-07 時点で、E2E 用のアカウントに `e2e-sample.srt` が数件残っている。マージのあとの最初の回の始めに消える
- PR で走る E2E は stg（`dev` の最新）を相手にするので、PR の変更そのものは確かめない
- GitHub の手動実行（workflow_dispatch）のボタンは、workflow が既定ブランチ（`main`）に入るまで出ない。それまでは、`dev` 向けの PR を開くか、手元から `npx playwright test` で回す

## 2026-12-07 取り込んだ直後に成功の帯が消える不具合（issue #72、`fix/72-appshell-remount`）

### 確認内容

- ログインの確認が後から終わったとき・ログアウトしたときに、各画面の中身の状態が残ること（自動テスト）
- ログインしていないときの画面の見た目が変わらないこと

### 結果

| 確認 | 結果 |
|------|------|
| `cd frontend && npx tsc --noEmit` | 通る |
| `npx vitest run` | `48 passed`（4 件追加） |
| 直す前の `AppShell.tsx` で、追加したテストを走らせる | 4 件とも失敗する |
| 手元のログイン画面（`/auth/sign-in`）を、直す前と後で撮る（幅 1280px と 390px） | どちらの幅も、画像が完全に同じ。撮った画面が、直す前は古い形、直したあとは新しい形（`.app-plain`）であることも確かめた |

### 残っていること

- 取り込んだ直後に帯と「学習を始める」が残ることは、`dev` に入って stg に出たあとに確かめる。PR #71 の E2E が `dev` に入っていれば、E2E の「左のメニューが出るまで待つ」を外しても通るか（issue #72 の完了条件）も、そのとき確かめる
- ログインしたあとの画面は、組み立て（`.app-shell` の中にメニューと中身）を変えていないので、見た目は変わらない

## 2026-12-08 プロフィール画面（issue #76、`feature/76-profile`）

`dev` から切ったブランチで、プロフィール画面（表示名と学習の記録）を確認した。見せ方は、オーナーがモックで決めた。手元の DB には `alembic upgrade head` でマイグレーション 0008 を当てた。

### 確認内容

- 表示名の保存と読み直し、空・長すぎる名前を保存しないこと、他人のプロフィールを読めない・変えられないこと（自動テスト）
- 単語帳から数える学習の記録（数、週の区切り）（自動テスト）
- 単語が 0 件のときに、画面の数とグラフが崩れないこと（手元の画面）

### 結果

| 確認 | 結果 |
|------|------|
| `docker compose exec backend pytest` | `408 passed, 1 warning`（`test_profile.py` に 20 件、`test_auth.py` に 2 件追加） |
| 文字数の確かめをわざと外す | `test_profile.py` が 1 件失敗する |
| 学習の記録を本人の分に絞る条件をわざと外す | `test_profile.py` が 1 件失敗する |
| `cd frontend && npx tsc --noEmit` | 通る |
| `npx vitest run` | `63 passed`（15 件追加） |
| `npx next build`（CI と同じダミーの値） | 通る。`/profile` ができる |
| 手元でログインして `/profile` を開く（単語 0 件、幅 756px） | 名前は「まだ決めていません」、4 つの数は 0 で 2 枚ずつ 2 段、帯は「単語を保存すると、ここに割合が出ます。」、2 つのグラフは 0 の線と 8 週の日付。メニューの下は人の形の印で、今いる画面として青い |
| 「名前を決める」で 21 文字を入れて「保存する」 | 入力欄が赤くなり、「名前は 20 文字以内にしてください。」と「21 / 20」が出て、送られない。「やめる」で閉じた |

### 残っていること

- 手元のアカウントでは名前を保存していない（保存と読み直しは自動テストで確かめた）。単語があるときのグラフの見た目と、名前の保存は、stg でオーナーが確かめる（issue #76 の完了条件）
- stg・本番には、デプロイのときにマイグレーション 0008 が当たる（列を足すだけで、データは消えない）
- 単語帳から消した単語は数えない。日ごとの復習の回数は出さない（答えの履歴を持たないため。オーナーの判断）
- アイコンの写真を変える機能は入れていない（別の issue に分ける）

## 2026-12-08 プロフィールのアイコン（issue #80、`feature/80-avatar`）

`dev` から切ったブランチで、プロフィールのアイコン（動物と小物、ごほうびの条件）を確認した。見せ方と条件の数は、オーナーがモックで決めた。手元の DB には `alembic upgrade head` でマイグレーション 0009 を当てた。

### 確認内容

- 動物と小物の保存と読み直し、用意していない値・まだ使えない小物を保存しないこと、他人のアイコンを変えられないこと（自動テスト）
- 覚えた数が条件に届くと小物が使えるようになり、下回ると外れて見えること（自動テスト）
- 窓で選んで保存すると、プロフィールとメニューの丸が変わり、再読み込みしても残ること（手元の画面）

### 結果

| 確認 | 結果 |
|------|------|
| `docker compose exec backend pytest` | `422 passed, 1 warning`（`test_profile.py` に 13 件、`test_auth.py` に 1 件追加。レビューのあと、メガネの境目と、小物を省いた送り方を断るテストを足した） |
| 小物の条件の確かめをわざと外す | `test_profile.py` が 2 件失敗する |
| 動物の名前の確かめをわざと外す | `test_profile.py` が 1 件失敗する |
| `cd frontend && npx tsc --noEmit` | 通る |
| `npx vitest run` | `74 passed`（11 件追加。レビューのあと、窓の中で Tab が回ることと Esc で閉じることのテストを足した） |
| 手元でログインして `/profile` の「アイコンを変える」を押す | 窓が開き、上に見本、「動物」「小物」のタブ、13 個の選択肢（最初は「頭文字」）、「やめる」「これにする」が出る |
| ネコを選び、「小物」のタブで見る（単語 0 件の人） | どの小物もネコにかぶせて並ぶ。リボンは押せ、メガネ〜王冠は薄く、鍵と条件（「単語帳 30 語」「覚えた 50 語」など）が出て押せない |
| リボンを選んで「これにする」 | 窓が閉じ、プロフィールの丸とメニューの丸がリボンのネコになる。再読み込みしても残る |
| 確かめたあと、「なし」と小物「なし」で保存し直す | 手元のアカウントのアイコンは未設定（人の形）に戻った |

### 残っていること

- 手元でのビルドは、開発中の画面のサーバーと同じフォルダを使うので行っていない。CI のビルドで確かめる
- 単語の多いアカウントで、条件に届いた小物が使えることの画面での確認と、スマホ幅での窓の見え方は、stg でオーナーが確かめる（issue #80 の完了条件）
- stg・本番には、デプロイのときにマイグレーション 0009 が当たる（列を足すだけで、データは消えない）

## 2026-12-08 デプロイの間にプロフィール画面が開けなくなる不具合（issue #80、`fix/80-avatar-missing`）

### 起きたこと

PR #81 を `dev` に入れた直後、stg でプロフィール（`/profile`）を開くと「This page couldn't load」になった（オーナーが見つけた）。Vercel の stg はマージの 1 分後（13:18 UTC）に新しくなっていた。Render の API は、作り直しとマイグレーション 0009 に数分かかるので、その間は古い API が `avatar` と `accessories` を返さず、新しい画面がそれを読もうとして止まったと考えられる。

### 結果

| 確認 | 結果 |
|------|------|
| `cd frontend && npx tsc --noEmit` | 通る |
| `npx vitest run` | `76 passed`（`api.test.ts` に 2 件追加。古い API の答えでも未設定として埋めること、新しい API の答えはそのまま使うこと） |

### 残っていること

- stg で、Render のデプロイが終わったあとにプロフィールが開けることと、マイグレーションが 0009 まで進んだことを確かめる

## 2026-12-09 3 回目のリリース（PR #83、`dev` → `main`）

プロフィール画面（issue #76）とアイコン選び（issue #80）を本番に入れたあとの確認。

### 結果

| 確認 | 結果 |
|------|------|
| 本番の Vercel（`pbl-individual-prod`） | マージのコミット（`0356b8e`）のデプロイが成功（GitHub のコミットの状態で確認） |
| 本番の API（`pbl-individual-api-prod`）の `/api/health` | `{"status":"ok","db":"ok"}` |
| 本番の API に、ログインせずに `/api/profile` | 401（ログインしてください）。存在しない住所は 404 なので、このリリースの API が動いている |
| マイグレーション 0008・0009 | API は起動のときに `alembic upgrade head` を流し、成功したときだけ立ち上がる（`backend/docker-entrypoint.sh`）。新しい API が立ち上がっているので、当たっている |
| 本番で `/profile` を開く・表示名を保存する・アイコン（動物と小物）を選んで保存する | すべてできた（オーナーが本番で確認） |

`main` への push で、本番の Vercel と Render に自動で入ることも、このリリースで確かめられた（2026-12-06 の「本番の自動デプロイの設定」で残していたこと）。
