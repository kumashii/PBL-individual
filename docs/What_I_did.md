# 開発記録（What I did）

このファイルは、レポート提出用の開発記録です。今回のPBL開発だけで使い、提出前に削除する予定です。

各プルリクエストで「何を追加・変更したか」を1節ずつ書いていきます。確認手順の詳細は [`docs/verification-log.md`](./verification-log.md) にあり、このファイルからはリンクします。

---

## 書き方（次のプルリクエスト用）

下のひな形をコピーして、このファイルの末尾に1節足してください。同じプルリクエストの中で追記します。

## （簡潔な題名）（PR #番号）

- **日付**: YYYY-MM-DD
- **issue**: （リンク）
- **プルリクエスト**: （リンク）
- **何をしたか**:
- **追加したファイル**:
- **変更したファイル**:
- **なぜ**:
- **どう確かめたか**: （1行と [`docs/verification-log.md`](./verification-log.md) へのリンク。確認ログがなければ、その旨を書く）
- **つまずいたこと**: （なければ、この項目は書かなくてよい）

---

## Docker Compose で開発環境を起動する（PR #9）

- **日付**: 2026-11-21
- **issue**: [#1](https://github.com/kumashii/PBL-individual/issues/1)
- **プルリクエスト**: [#9](https://github.com/kumashii/PBL-individual/pull/9)（マージ済み）
- **何をしたか**:
  `docker compose up` で、画面（Next.js）、API（FastAPI）、データベース（PostgreSQL）の3つをまとめて起動できるようにした。起動順は、データベースが正常になってから API、API が正常になってから画面、である。API の `GET /api/health` は、データベースにつながるときは成功、つながらないときは失敗を返す。起動手順を README に書き、秘密情報用の `.env` は Git に載せないようにした。Alembic（データベースの表を安全に作る仕組み）は、この時点では入れておらず、次の issue #2 に回した。
- **追加したファイル**:
  - 全体: `docker-compose.yml`、`.env.example`、`.gitignore`、`README.md`
  - バックエンド: `backend/Dockerfile`、`backend/.dockerignore`、`backend/requirements.txt`、`backend/app/__init__.py`、`backend/app/main.py`、`backend/app/config.py`、`backend/app/database.py`、`backend/app/api/__init__.py`、`backend/app/api/health.py`
  - フロントエンド: `frontend/Dockerfile`、`frontend/.dockerignore`、`frontend/docker-entrypoint.sh`、`frontend/package.json`、`frontend/package-lock.json`、`frontend/tsconfig.json`、`frontend/next.config.ts`、`frontend/next-env.d.ts`、`frontend/src/app/layout.tsx`、`frontend/src/app/page.tsx`、`frontend/src/app/globals.css`
  - 文書: `docs/verification-log.md`
- **変更したファイル**:
  - `docs/design.md`（ヘルスチェックの約束、Compose の起動順、ディレクトリ構成を実装に合わせた）
- **なぜ**:
  あとから学習機能を足していくために、まず手元で画面・API・データベースをまとめて起動できる土台が必要だった（issue #1）。
- **どう確かめたか**:
  3つのコンテナが起動し、トップページが表示され、データベースの起動・停止に合わせてヘルスチェックが成功・失敗することを確認した。詳細は [`docs/verification-log.md`](./verification-log.md) の「環境構築（issue #1）」と「レビュー反映」を参照。
- **つまずいたこと**:
  レビューを受けて、起動順（データベース → API → 画面）と、Docker のコピー対象から `.env` を外す設定を直した。また、確認に使った環境では Docker の通信設定の都合で、最初のヘルスチェックが失敗した。アプリの不具合ではなく、通常の Docker 環境では不要な対処だった。詳細は検証ログに記録している。

---

## ブランチの流れとルールを更新する（PR #11）

- **日付**: 2026-11-21
- **issue**: [#10](https://github.com/kumashii/PBL-individual/issues/10)
- **プルリクエスト**: [#11](https://github.com/kumashii/PBL-individual/pull/11)（マージ済み）
- **何をしたか**:
  `docs/workflow-rules.md` を、新しい進め方に合わせて直した（バージョン 0.2 から 0.3）。作業ブランチは `dev` から切り、プルリクエストも `dev` 向けに出す流れにした。「環境とリリース」の節を追加し、dev（手元の開発）、stg（公開前の確認）、prod（本番）の意味と、本番へ出すときのルールを書いた。issue の閉じ方（`Closes #N` は既定ブランチへのマージでしか自動で閉じないこと）と、ボット同士で勝手に会話しない・レビューはユーザーの指示があるときだけ行う、という決め事も追記した。既定ブランチは `main` のまま（変更するかどうかはユーザーが判断する）と明記した。
- **追加したファイル**:
  なし
- **変更したファイル**:
  - `docs/workflow-rules.md`
- **なぜ**:
  ブランチの使い方と、公開の流れ（dev / stg / prod）を文書に残し、あとから迷わないようにするため（issue #10）。
- **どう確かめたか**:
  ドキュメントだけの変更で、コードへの影響はないことを確認した。この変更についての検証ログ追記はない。
- **つまずいたこと**:
  （なし）

---

## Alembic と sources の仮保存で画面から DB までつなぐ（PR #12）

- **日付**: 2026-11-21
- **issue**: [#2](https://github.com/kumashii/PBL-individual/issues/2)
- **プルリクエスト**: [#12](https://github.com/kumashii/PBL-individual/pull/12)（マージ済み）
- **何をしたか**:
  画面から API を通して、データベースの `sources` 表に表示名を保存し、一覧を画面に戻す「細い道」を通した。Alembic を入れ、最初のマイグレーションで `sources` 表を作る。backend コンテナの起動時に、そのマイグレーションを自動で当てる。`POST /api/sources` で保存し、`GET /api/sources` で新しい順の一覧を返す。空の表示名や 500 文字を超える表示名は受け付けない。トップページに仮のフォームを置き、送ると一覧の先頭に出る。設計書・要件定義書・README・検証ログも実装に合わせた。
- **追加したファイル**:
  - Alembic: `backend/alembic.ini`、`backend/alembic/env.py`、`backend/alembic/script.py.mako`、`backend/alembic/versions/0001_sources_create_sources_table.py`、`backend/docker-entrypoint.sh`
  - バックエンド: `backend/app/models.py`、`backend/app/schemas.py`、`backend/app/api/sources.py`、`backend/app/api/errors.py`
  - フロントエンド: `frontend/src/lib/api.ts`、`frontend/src/components/ProvisionalSourceForm.tsx`
- **変更したファイル**:
  - `backend/Dockerfile`、`backend/requirements.txt`、`backend/app/main.py`、`backend/app/database.py`
  - `frontend/src/app/page.tsx`、`frontend/src/app/globals.css`
  - `docs/design.md`、`docs/requirements.md`、`docs/verification-log.md`、`README.md`
- **なぜ**:
  環境はできたが、まだ画面からデータベースへデータを届ける道がなかった。本格的な学習機能の前に、保存と一覧だけを先につないでおくため（issue #2）。
- **どう確かめたか**:
  起動時に表が作られること、保存と一覧、画面からの送信、入力チェック、ボリュームを消したあとの作り直し、データベース停止時のヘルスチェックを確認した。詳細は [`docs/verification-log.md`](./verification-log.md) の「細い道（issue #2）」を参照。
- **つまずいたこと**:
  （なし）

---

## 開発記録 What_I_did.md を追加する（PR #14）

- **日付**: 2026-11-21
- **issue**: [#13](https://github.com/kumashii/PBL-individual/issues/13)
- **プルリクエスト**: [#14](https://github.com/kumashii/PBL-individual/pull/14)（マージ済み）
- **何をしたか**:
  レポート提出用の開発記録 `docs/What_I_did.md` を新しく作り、これまでの PR #9、#11、#12 の内容を書き起こした。あわせて `docs/workflow-rules.md` に、今回のPBL限定の記録ルールを短く追記し、バージョンを 0.4 にした。
- **追加したファイル**:
  - `docs/What_I_did.md`
- **変更したファイル**:
  - `docs/workflow-rules.md`
- **なぜ**:
  レポートに「何を追加・変更したか」をまとめるため、プルリクエストごとの記録を1つのファイルに残す必要がある。Griff が忘れないよう、ルールにも短く書いておく。
- **どう確かめたか**:
  ドキュメントだけの変更である。これまでの節の内容は、各プルリクエストの説明・ファイル一覧・検証ログと突き合わせて確認した。コードは変更していない。
- **つまずいたこと**:
  （なし）

---

## テストの方針をルールに追加する（PR #16）

- **日付**: 2026-11-21
- **issue**: [#15](https://github.com/kumashii/PBL-individual/issues/15)
- **プルリクエスト**: [#16](https://github.com/kumashii/PBL-individual/pull/16)（マージ済み、2026-11-21）
- **何をしたか**:
  `docs/workflow-rules.md` に「テストの方針」の節を追加し、バージョンを 0.4 から 0.5 にした。インターンでの進め方を、今回のPBLの規模に合わせて書いた。あわせて、フェーズ完了時のチェックリストに自動テストの項目を足し、プルリクエストの説明とリリースのルールにも、テストの確認を追記した。このファイルでは、PR #12 をマージ済みに直し、PR #14 の節に番号を書いた。
- **追加したファイル**:
  なし
- **変更したファイル**:
  - `docs/workflow-rules.md`
  - `docs/What_I_did.md`
- **なぜ**:
  手で動かす確認のルールしかなく、自動テストをいつ、どれだけ書くかが決まっていなかった。#3 以降の実装で同じ基準にするため、ルールに残す必要があった。
- **どう確かめたか**:
  ドキュメントだけの変更である。コードは変更していない。追加した方針が、チェックリストとリリースの節、および本ファイルの記録と食い違っていないことを確認した。
- **つまずいたこと**:
  （なし）

---

## AI向けの入り口 AGENTS.md と CLAUDE.md を追加する（PR #18）

- **日付**: 2026-11-21
- **issue**: [#17](https://github.com/kumashii/PBL-individual/issues/17)
- **プルリクエスト**: [#18](https://github.com/kumashii/PBL-individual/pull/18)（マージ済み、2026-11-21）
- **何をしたか**:
  ルートに `AGENTS.md` と `CLAUDE.md` を追加した。どの AI でも、最初に読むファイルと必ず守ることがそろう入り口にした。Colette のレビューを受けて、テストの書き方を「#3 以降」「自動テストがある場合」に合わせ、結果を PR の説明と `docs/What_I_did.md` の両方に書くとした。あわせて `docs/workflow-rules.md` のプルリクエスト説明の項目を、流れの手順3とチェックリスト14に揃え、ルートの `AGENTS.md` / `CLAUDE.md` を主要ドキュメントに足し、バージョンを 0.5 から 0.6 にした。このファイルでは、PR #16 の節をマージ済みに直した。
- **追加したファイル**:
  - `AGENTS.md`
  - `CLAUDE.md`
- **変更したファイル**:
  - `docs/workflow-rules.md`
  - `docs/What_I_did.md`
- **なぜ**:
  どの AI が読んでも、同じルールに従って進めるようにするため。
- **どう確かめたか**:
  ドキュメントだけの変更である。コードは変更していない。このプルリクエストでは自動テストを実行していない（いまのリポジトリに `pytest` はまだ入っていない）。
- **つまずいたこと**:
  （なし）

---

## pytest を導入し、API の自動テストを追加する（PR #20）

- **日付**: 2026-11-21
- **issue**: [#19](https://github.com/kumashii/PBL-individual/issues/19)
- **プルリクエスト**: [#20](https://github.com/kumashii/PBL-individual/pull/20)（マージ済み、2026-11-21）
- **何をしたか**:
  バックエンドに pytest を入れ、#2 で作った `GET /api/health`、`POST /api/sources`、`GET /api/sources` の自動テストを 14 件書いた。`docker compose exec backend pytest` で実行できる。開発用の DB を汚さないよう、同じ PostgreSQL の中にテスト専用の DB（`subtitle_learning_test`）を自動で作り、マイグレーションを当てて使う。各テストは終わるとロールバックするので、テスト用の DB にもデータは残らない。テスト用の依存は `requirements-dev.txt` に分け、開発用のイメージに入れた。issue の項目に加えて、設計書にある「`created_at` が同じときは `id` の降順」と「JSON として壊れた本文も `INVALID_REQUEST`」もテストした。このファイルでは、PR #18 の節をマージ済みに直した。
- **追加したファイル**:
  - `backend/requirements-dev.txt`、`backend/pytest.ini`
  - `backend/tests/__init__.py`、`backend/tests/conftest.py`、`backend/tests/test_health.py`、`backend/tests/test_sources.py`
- **変更したファイル**:
  - `backend/Dockerfile`
  - `docs/design.md`、`docs/verification-log.md`、`docs/What_I_did.md`、`README.md`
- **なぜ**:
  `docs/workflow-rules.md` の「テストの方針」で、#3 以降は API ごとに自動テストを書くことになった。その土台と、まだテストのなかった #2 の API のテストが必要だった（issue #19）。
- **どう確かめたか**:
  `docker compose exec backend pytest` を実行し、`14 passed, 1 warning` を確認した。テストのあと、開発用の DB とテスト用の DB にデータが残っていないことも確認した。詳細は [`docs/verification-log.md`](./verification-log.md) の「バックエンドの自動テスト（issue #19）」を参照。
- **つまずいたこと**:
  テストを 1 つのトランザクションに包むと、PostgreSQL の `now()` がどの行でも同じ時刻になる。そのため、API で続けて保存するだけでは「新しい順」を確かめられなかった。並び順のテストでは、`created_at` をずらした行を直接入れるようにした。また、設計書のディレクトリ構成ではテストをリポジトリ直下の `tests/` に置く案だったが、backend コンテナからは見えないため、`backend/tests/` に置き、設計書を直した。

---

## workflow-rules の「テストの方針」を実態に合わせる（PR #22）

- **日付**: 2026-11-21
- **issue**: [#21](https://github.com/kumashii/PBL-individual/issues/21)
- **プルリクエスト**: [#22](https://github.com/kumashii/PBL-individual/pull/22)（マージ済み、2026-11-21）
- **何をしたか**:
  `docs/workflow-rules.md` の「テストの方針」から、「`/api/health` と `/api/sources` の自動テストがまだない」という古い記述を消し、PR #20 で追加済みと書き直した。あわせて「テストの置き場所と DB の扱い」を足し、テストは `backend/tests/` に置くこと、テスト用の道具は `backend/requirements-dev.txt` に書くこと、テスト専用 DB とロールバックでデータを残さないことを書いた。バージョンを 0.6 から 0.7 にした。このファイルでは、PR #20 の節をマージ済みに直した。
- **追加したファイル**:
  （なし）
- **変更したファイル**:
  - `docs/workflow-rules.md`
  - `docs/What_I_did.md`
- **なぜ**:
  PR #20 で自動テストが入り、ルールの記述が実態と合わなくなったため。次に実装する人が、テストをどこにどう書けばよいか迷わないようにするため。
- **どう確かめたか**:
  ドキュメントだけの変更である。コードは変更していないため、自動テストは実行していない。

---

## workflow-rules に「コードの書き方」を足す（PR #27）

- **日付**: 2026-11-22
- **issue**: [#26](https://github.com/kumashii/PBL-individual/issues/26)
- **プルリクエスト**: [#27](https://github.com/kumashii/PBL-individual/pull/27)（マージ済み、2026-11-22）
- **何をしたか**:
  `docs/workflow-rules.md` に「コードの書き方」の章を足した。処理の分け方（バックエンド）、マイグレーション、コメントの3つの小節を書いた。あわせて `AGENTS.md` の「必ず守ること」に2行足し、バージョンを 0.7 から 0.8 にした。このファイルでは、PR #22 の節をマージ済みに直した。
- **追加したファイル**:
  （なし）
- **変更したファイル**:
  - `docs/workflow-rules.md`
  - `AGENTS.md`
  - `docs/What_I_did.md`
- **なぜ**:
  コードの書き方の約束をそろえ、#23 以降の実装で守れるようにするため。#23 の PR #25 はこの PR より先に開いたので、合っているかはこの PR のマージ後に確かめる。インターン資料から学んだ一般的なやり方だけを取り入れ、他社固有の情報は入れていない。
- **どう確かめたか**:
  ドキュメントだけの変更である。コードは変更していないため、自動テストは実行していない。

---

## 字幕の取り込み API を作る（PR #25）

- **日付**: 2026-11-21
- **issue**: [#23](https://github.com/kumashii/PBL-individual/issues/23)（親 issue [#3](https://github.com/kumashii/PBL-individual/issues/3)）
- **プルリクエスト**: [#25](https://github.com/kumashii/PBL-individual/pull/25)（マージ済み、2026-11-22）
- **何をしたか**:
  英語字幕を取り込んで DB に保存する API を作った（FR-001 / FR-002 のバックエンド）。マイグレーションで `subtitle_cues` 表を追加した。`POST /api/sources/youtube` は、YouTube の URL か動画 ID から英語字幕を取って保存する。人が付けた字幕を優先し、無ければ自動生成の字幕を使う。タイトルは oEmbed で取り、取れないときは動画 ID にする。`POST /api/sources/files` は、`.srt` / `.vtt`（UTF-8、2MB まで）を自前のパーサで解析して保存する。`GET /api/sources/{source_id}` は、ソースと字幕を返す。失敗したときは、設計書 7 章の形式で、原因ごとに日本語のメッセージを返す。自動テストは 74 件増えて 88 件になった。レビューを受けて、`/v/ID` 形式と `music.youtube.com` の URL のテストを足した。画面は issue #24 で作る。このファイルでは、PR #22 の節をマージ済みに直した。
- **追加したファイル**:
  - `backend/alembic/versions/0002_subtitle_cues_create_subtitle_cues_table.py`
  - `backend/app/services/__init__.py`、`backend/app/services/subtitle_parser.py`、`backend/app/services/youtube_transcript.py`
  - `backend/tests/test_source_import.py`、`backend/tests/test_subtitle_parser.py`、`backend/tests/test_youtube_transcript.py`、`backend/tests/fixtures/sample.srt`、`backend/tests/fixtures/sample.vtt`
- **変更したファイル**:
  - `backend/app/api/sources.py`、`backend/app/models.py`、`backend/app/schemas.py`、`backend/app/main.py`、`backend/requirements.txt`
  - `docs/design.md`、`docs/verification-log.md`、`docs/What_I_did.md`、`README.md`
- **なぜ**:
  学習の素材になる英語字幕を、YouTube と手元のファイルの 2 つの経路で取り込めるようにするため（issue #23）。YouTube の字幕取得は非公式のライブラリなので、止まってもファイルで学習を続けられるようにした。
- **どう確かめたか**:
  `docker compose exec backend pytest` で `88 passed, 1 warning` を確認した。テストでは YouTube に接続せず、差し替えている。わざとバグを入れて、テストが失敗することも確かめた。手でも、本物の YouTube 2 本、サンプルの `.srt` / `.vtt`、2MB 弱のファイル、各種のエラー、マイグレーションの戻しとやり直しを確認した。詳細は [`docs/verification-log.md`](./verification-log.md) の「字幕の取り込み API（issue #23）」を参照。
- **つまずいたこと**:
  `subtitle_cues` には `text` という列がある。そのため、モデルのクラスの中で SQLAlchemy の `text()` 関数が列の名前に隠れてしまう。このクラスでは別名の `sql_text` を使った。また、YouTube の字幕の本文には改行や `&amp;` が入るので、ファイルのパーサと同じ方法で整えるようにした。

---

## トップ画面から字幕を取り込めるようにする（PR #28）

- **日付**: 2026-11-22
- **issue**: [#24](https://github.com/kumashii/PBL-individual/issues/24)（親 issue [#3](https://github.com/kumashii/PBL-individual/issues/3)）
- **プルリクエスト**: [#28](https://github.com/kumashii/PBL-individual/pull/28)（マージ済み、2026-11-22）
- **何をしたか**:
  トップ画面の仮のフォームを外し、YouTube の URL 入力と字幕ファイルの選択から字幕を取り込めるようにした（FR-001 / FR-002 の画面）。取り込み中はボタンを押せなくして「取り込み中…」と出す。成功したら「○件の字幕を保存しました（タイトル）。」と出し、一覧を取り直して、取り込んだものを強調する。失敗したら、API が返す原因ごとの日本語を出す。字幕が取れない動画では、ファイル読み込みの案内を添える。ファイルは、送る前に拡張子と 2MB を画面でも確かめる。見た目は白基調で、緑の厚みのあるボタンにした。このファイルでは、PR #25 と PR #27 の節をマージ済みに直した。
- **追加したファイル**:
  - `frontend/src/components/SourceImportPanel.tsx`、`frontend/src/components/YoutubeImportForm.tsx`、`frontend/src/components/SubtitleFileImportForm.tsx`、`frontend/src/components/SourceList.tsx`
  - `frontend/src/lib/importMessages.ts`
- **変更したファイル**:
  - `frontend/src/app/page.tsx`、`frontend/src/app/globals.css`、`frontend/src/lib/api.ts`
  - `docs/design.md`、`docs/verification-log.md`、`docs/What_I_did.md`、`README.md`
- **削除したファイル**:
  - `frontend/src/components/ProvisionalSourceForm.tsx`（仮の API とそのテストは残した）
- **なぜ**:
  #23 で作った取り込みの API を、画面から使えるようにするため（issue #24）。
- **どう確かめたか**:
  型チェック（`tsc --noEmit`）と `pytest`（`88 passed, 1 warning`）が通ることを確認した。オーナーが画面から本物の YouTube の URL を取り込み、タイトルが表示されることを確かめた。ログでは、自動生成の字幕が使われていた。オーナーが画面から `sample.srt` と `sample.vtt` を取り込み、どちらも 3 行が正しく保存されたことを、ログと DB で確かめた。画面が呼ぶ API は、CORS を含めてコマンドで確かめた。詳細は [`docs/verification-log.md`](./verification-log.md) の「トップ画面の字幕の取り込み（issue #24）」を参照。
- **つまずいたこと**:
  ブラウザを自動で操作する手段が使えなかったため、画面の操作はオーナーに手で行ってもらい、結果はバックエンドのログで突き合わせた。

---

## 学習画面で動画と字幕を同期して表示する（PR #29）

- **日付**: 2026-11-22
- **issue**: [#4](https://github.com/kumashii/PBL-individual/issues/4)
- **プルリクエスト**: [#29](https://github.com/kumashii/PBL-individual/pull/29)（マージ済み、2026-11-22）
- **何をしたか**:
  学習画面 `/study/{source_id}` を作った（FR-003）。YouTube の字幕では、公式の IFrame Player で動画を埋め込み、再生位置に合わせて今のセリフを緑で示す。今のセリフが字幕一覧の枠の上のほうに来るように、枠の中だけをスクロールする。行を押すと、そのセリフから再生する。ファイルの字幕では、動画を出さずに一覧だけを表示する。字幕の本文は単語ごとに分けて表示し、#5 で意味の表示をつなげられるようにした。トップ画面の成功メッセージに「学習を始める」のリンクを付け、一覧のタイトルからも学習画面を開けるようにした。このファイルでは、PR #28 の節をマージ済みに直した。
- **追加したファイル**:
  - `frontend/src/app/study/[sourceId]/page.tsx`
  - `frontend/src/components/StudyView.tsx`、`frontend/src/components/YoutubePlayer.tsx`、`frontend/src/components/CueList.tsx`
  - `frontend/src/lib/cues.ts`
- **変更したファイル**:
  - `frontend/src/lib/api.ts`、`frontend/src/components/SourceImportPanel.tsx`、`frontend/src/components/SourceList.tsx`、`frontend/src/app/globals.css`
  - `docs/design.md`、`docs/verification-log.md`、`docs/What_I_did.md`、`README.md`
- **なぜ**:
  取り込んだ字幕を、動画と並べて、今話しているセリフがわかる形で学べるようにするため（issue #4）。
- **どう確かめたか**:
  型チェック（`tsc --noEmit`）と `pytest`（`88 passed, 1 warning`）が通ることを確認した。画面が呼ぶ API は CORS を含めてコマンドで確かめ、今の行を探す処理と単語の分け方は node で直接呼んで確かめた。オーナーが画面で、YouTube の字幕の再生中のハイライトと一覧の追従、行を押したときの移動、`sample.srt` の一覧表示を確かめ、ログでも学習画面の読み込みを確かめた。詳細は [`docs/verification-log.md`](./verification-log.md) の「学習画面（issue #4）」を参照。
- **つまずいたこと**:
  自動生成の字幕は、前の行が終わる前に次の行が始まることが多く（153 行のうち 149 か所）、「再生位置を含む行」が 2 つになる。後から始まった行を今の行とすることにした。

---

## 動画プレイヤーの片付け後にタイマーが残らないようにする（PR #32）

- **日付**: 2026-11-22
- **issue**: [#31](https://github.com/kumashii/PBL-individual/issues/31)
- **プルリクエスト**: [#32](https://github.com/kumashii/PBL-individual/pull/32)（マージ済み、2026-11-22）
- **何をしたか**:
  `YoutubePlayer.tsx` の `onReady` と `onError` の先頭で、画面の片付けが済んでいないかを確かめるようにした。片付けのあとに `onReady` が呼ばれても、再生位置を読むタイマーを起動しない。タイマーは、その effect で作ったプレイヤーを読むようにした。このファイルでは、PR #29 の節をマージ済みに直した。
- **変更したファイル**:
  - `frontend/src/components/YoutubePlayer.tsx`
  - `docs/verification-log.md`、`docs/What_I_did.md`
- **なぜ**:
  PR #29 のレビューで、片付けのあとに `onReady` が遅れて届くと、誰も止められないタイマーが残ると指摘されたため（issue #31）。片付けの `clearInterval` は、その時点でまだ起動していないタイマーを止められない。開発時に React が画面を二重に作るときに起きやすい。
- **どう確かめたか**:
  型チェック（`tsc --noEmit`）と `pytest`（`88 passed, 1 warning`）が通ることを確認した。問題の状況は手で狙って起こせないため、直したことはコードの読み合わせで確かめた。オーナーが画面で、ハイライトと行を押したときの移動が今までどおり動き、トップとの行き来を繰り返しても変わらないことを確かめた。詳細は [`docs/verification-log.md`](./verification-log.md) の「動画プレイヤーの片付け後のタイマー（issue #31）」を参照。

---

## 字幕の単語を押すと意味と発音記号が出るようにする（PR #33）

- **日付**: 2026-11-22
- **issue**: [#5](https://github.com/kumashii/PBL-individual/issues/5)
- **プルリクエスト**: [#33](https://github.com/kumashii/PBL-individual/pull/33)（マージ済み、2026-11-22）
- **何をしたか**:
  単語の意味を引く API `GET /api/dictionary?word=...` を作った（FR-004）。バックエンドが無料の Free Dictionary API を呼び、意味・品詞・発音記号を返す。受け取った語は、小文字にし、前後の記号を外してから引く。辞書にない語は 404、英字でない語は 400、辞書につながらないときは 502 を返す。`world's` のように `'s` が付いた語は、見つからなければ `'s` を外して引き直す。学習画面では、字幕の単語を押すと画面の下にポップアップを出し、発音記号と品詞ごとの語釈（最大 3 件）を見せる。「単語帳に保存」ボタンは置いたが、#6 まで押せない。設計書 3.5 の応答を、品詞がわかる形（`meanings`）に変えた。このファイルでは、PR #32 の節をマージ済みに直した。
- **追加したファイル**:
  - `backend/app/api/dictionary.py`、`backend/app/services/dictionary.py`、`backend/tests/test_dictionary.py`
  - `frontend/src/components/WordPopup.tsx`
- **変更したファイル**:
  - `backend/app/main.py`、`backend/app/config.py`、`backend/app/schemas.py`
  - `frontend/src/components/StudyView.tsx`、`frontend/src/components/CueList.tsx`、`frontend/src/lib/api.ts`、`frontend/src/lib/cues.ts`、`frontend/src/app/globals.css`
  - `docs/design.md`、`docs/verification-log.md`、`docs/What_I_did.md`、`README.md`
- **なぜ**:
  字幕を読んでいてわからない単語を、学習を止めずにその場で調べられるようにするため（issue #5）。
- **どう確かめたか**:
  型チェック（`tsc --noEmit`）と `pytest`（`128 passed, 1 warning`）が通ることを確認した。自動テストでは辞書 API に接続せず、`requests.get` を差し替えて、成功・見つからない・タイムアウト・想定しない応答を確かめた。動いているバックエンドから本物の辞書を引き、`hello`、見つからない語、`world's`、数字を確かめた。オーナーが画面で、単語を押すと意味と発音記号が出ること、`I'm` では「見つかりませんでした」と出て画面が壊れないこと、「閉じる」と Esc で閉じ、再生位置が変わらないことを確かめた。詳細は [`docs/verification-log.md`](./verification-log.md) の「単語の意味の表示（issue #5）」を参照。
- **つまずいたこと**:
  字幕によく出る `I'm` や `you're` などの短縮形は、Free Dictionary API に無かった。`'s` だけは外して引き直すことにし、ほかは「見つかりませんでした」と出す。

---

## 単語帳で単語を保存・一覧・削除できるようにする（PR #35）

- **日付**: 2026-11-22
- **issue**: [#6](https://github.com/kumashii/PBL-individual/issues/6)
- **プルリクエスト**: [#35](https://github.com/kumashii/PBL-individual/pull/35)（マージ済み、2026-11-22）
- **何をしたか**:
  単語帳を作った（FR-005）。マイグレーション `0003_vocabulary_items` で表を足し、保存・一覧・削除の API を作った。同じ字幕行の同じ単語は、一意制約（`word`, `cue_id`）で二重に保存しない。二重に保存しようとしたときはエラーにせず、すでにある 1 件を HTTP 200 で返す。学習画面のポップアップの「単語帳に保存」で、単語・意味（ポップアップに出た品詞ごとの語釈すべて）・発音・出てきたセリフ・出典を保存する。単語帳画面 `/vocabulary` を作り、一覧、出典の学習画面を開く（出てきた行に印を付ける）、削除ができるようにした。ヘッダーを全画面共通にし、保存済みの単語数を出すようにした。二重保存の判定（同じ単語＋同じ字幕行）、二重保存時の表示（「保存済み」）、意味の残し方（ポップアップに出た分すべて）は、オーナーに選んでもらった。このファイルでは、PR #33 の節をマージ済みに直した。レビューを受けて、保存・一覧・削除の中身を `app/services/vocabulary.py` に移し、入口を薄くした。設計書の単語の長さの上限（整形後 64 文字）、出典の行と再生中の行が重なったときの見せ方、ヘッダーの件数を取れなかったときの表示（「!」）も直した。
- **追加したファイル**:
  - `backend/alembic/versions/0003_vocabulary_items_create_vocabulary_items_table.py`、`backend/app/api/vocabulary.py`、`backend/app/services/vocabulary.py`、`backend/tests/test_vocabulary.py`
  - `frontend/src/app/vocabulary/page.tsx`、`frontend/src/components/AppHeader.tsx`、`frontend/src/components/VocabularyProvider.tsx`、`frontend/src/components/VocabularyList.tsx`、`frontend/src/lib/dictionary.ts`
- **変更したファイル**:
  - `backend/app/models.py`、`backend/app/schemas.py`、`backend/app/main.py`
  - `frontend/src/app/layout.tsx`、`frontend/src/app/page.tsx`、`frontend/src/app/study/[sourceId]/page.tsx`、`frontend/src/components/StudyView.tsx`、`frontend/src/components/WordPopup.tsx`、`frontend/src/components/CueList.tsx`、`frontend/src/lib/api.ts`、`frontend/src/app/globals.css`
  - `docs/design.md`、`docs/verification-log.md`、`docs/What_I_did.md`、`README.md`
- **なぜ**:
  調べた単語を、出てきたセリフと一緒に残し、あとから見直せるようにするため（issue #6）。ここまでで MVP（FR-001〜FR-005）がそろう。
- **どう確かめたか**:
  型チェック（`tsc --noEmit`）と `pytest`（レビュー後の修正のあとで `155 passed, 1 warning`）が通ることを確認した。マイグレーションは開発用の DB に当て、戻して当て直せることを確かめた。動いているバックエンドで、保存・二重保存・一覧・削除を CORS を含めて確かめた。オーナーが画面で、ポップアップから保存すると単語帳に出てヘッダーの数が増えること、「保存済み」の表示、再読み込みしても残ること、「開く」で出典の行に印が付くこと、削除できることを確かめた。詳細は [`docs/verification-log.md`](./verification-log.md) の「単語帳（issue #6）」を参照。
- **つまずいたこと**:
  ドキュメントを書き足すスクリプトが文字コードのエラーで止まり、最初のコミットに検証ログと `What_I_did.md` が入っていなかった。追加のコミットで足した。また、ほぼ同時の二重保存のテストが、最初は差し替えた関数の書き方の誤りでその処理を通っていなかった。コードをわざと壊してもテストが失敗しなかったことで気づき、直した。

## 自動生成字幕を一文ずつにまとめて表示する（PR #36）

- **日付**: 2026-11-22
- **issue**: [#30](https://github.com/kumashii/PBL-individual/issues/30)
- **プルリクエスト**: [#36](https://github.com/kumashii/PBL-individual/pull/36)（マージ済み、2026-11-22）
- **何をしたか**:
  YouTube の字幕を取り込むとき、保存する前に一文ずつの行にまとめ直すようにした。行をつなげてから文末で切り直し、行の途中で文が終わるときは、行の時間を文字数の割合で配って時刻を見積もる。自動生成字幕の行の重なりは、次の行の開始をその行の終わりとみなして除く。160 文字を超える一文は、なるべく同じ長さに分け、読点があればそこで切る。略語（`Mr.` `U.S.` など）では切らない。句読点の無い字幕のため、行間が 2 秒以上空いたら切る。`[Music]` のような音だけの行は 1 行のまま残す。もともと一文ずつの字幕は、本文も時刻も変わらない。まとめる時期（取り込み時）、取り込み済みのソースの扱い（そのまま残す）、対象（YouTube の字幕すべて）は、オーナーに選んでもらった。このファイルでは、PR #35 の節をマージ済みに直した。
- **追加したファイル**:
  - `backend/app/services/sentence_cues.py`、`backend/tests/test_sentence_cues.py`
- **変更したファイル**:
  - `backend/app/services/youtube_transcript.py`、`backend/tests/test_youtube_transcript.py`
  - `docs/design.md`、`docs/verification-log.md`、`docs/What_I_did.md`
- **なぜ**:
  YouTube の自動生成字幕は文の途中で区切られて届き、学習画面で一文として読みにくいため（issue #30）。学習画面に出す行は DB に保存した行そのもので、単語帳もその行を出典として指す。表示するときにまとめると出典の行がずれるので、取り込み時にまとめることにした。
- **どう確かめたか**:
  `pytest`（`169 passed, 1 warning`）が通ることを確認した。まとめる処理を 8 通りわざと壊し、どれもテストが失敗することを確かめた。開発用の DB にある自動生成字幕 153 行をまとめると 110 行になり、語の並びが元と同じであることを確かめた。動いているバックエンドで同じ動画を取り込み、一文ずつで保存されることを確かめた。オーナーが画面で、一文ずつ表示されること、再生中の行のハイライト、行を押してその位置に飛ぶことを確かめた。詳細は [`docs/verification-log.md`](./verification-log.md) の「自動生成字幕を一文ずつにまとめる（issue #30）」を参照。
- **つまずいたこと**:
  長すぎる文を上限いっぱいで切ると、`same.` だけの短い切れ端が残った。切れ端の数を先に決め、なるべく同じ長さに分けるように直した。また、わざと壊して確かめたとき、2 か所はテストが失敗しなかった。テストの例を足し、その途中で、読点で切ると残りが上限を超える誤りも見つけて直した。

## 単語の意味を日本語で出す（PR #38）

- **日付**: 2026-11-22
- **issue**: [#34](https://github.com/kumashii/PBL-individual/issues/34)
- **プルリクエスト**: [#38](https://github.com/kumashii/PBL-individual/pull/38)（マージ済み、2026-11-22）
- **何をしたか**:
  英和辞書 EJDict（パブリックドメイン CC0）を `backend/app/data/` に同梱し、単語ポップアップに日本語の意味を出すようにした。`GET /api/dictionary` の応答に `japanese_meanings` を加えた。発音記号は今まで通り Free Dictionary API から取る。英和辞書に載っていれば、英英辞書に無い語（`I'm` など）や英英辞書につながらないときも、日本語の意味を返す。ポップアップでは、日本語の意味があれば英英の語釈は出さず、無ければ「日本語の意味は見つかりませんでした」と添えて英英の語釈を出す。単語帳には日本語の意味を保存する。データの持ち方（ファイルで同梱）、英英の扱い（日本語があれば出さない）、英和に無い語（英英だけ出す）、保存する意味（日本語）は、オーナーに選んでもらった。README にライセンスを書いた。このファイルでは、PR #36 の節をマージ済みに直した。レビューを受けて、要件定義書 FR-004 の辞書の記述を直し、綴り違いのテストを足し、英英辞書が落ちているときに `world's` のような語で日本語の意味が引けなかった点を直した。
- **追加したファイル**:
  - `backend/app/services/ejdict.py`、`backend/app/data/ejdict.tsv.gz`、`backend/app/data/EJDICT_LICENSE`、`backend/app/data/README.md`、`backend/tests/test_ejdict.py`
- **変更したファイル**:
  - `backend/app/services/dictionary.py`、`backend/app/schemas.py`、`backend/tests/test_dictionary.py`
  - `frontend/src/components/WordPopup.tsx`、`frontend/src/lib/api.ts`、`frontend/src/lib/dictionary.ts`、`frontend/src/app/globals.css`
  - `docs/design.md`、`docs/requirements.md`、`docs/verification-log.md`、`docs/What_I_did.md`、`README.md`
- **なぜ**:
  英英辞書の語釈は、英語学習者には読みにくいため（issue #34）。翻訳サービスは無料枠でもカードの登録が要るものが多いので、登録も料金も要らない EJDict を同梱した。
- **どう確かめたか**:
  型チェック（`tsc --noEmit`）と `pytest`（レビュー後の修正のあとで `186 passed, 1 warning`）が通ることを確認した。辞書の処理を 9 通りわざと壊し、どれもテストが失敗することを確かめた。動いているバックエンドで、英和と英英の両方にある語、英和だけ・英英だけにある語、どちらにも無い語を引いて確かめた。オーナーが画面で、日本語の意味が出ること、発音記号が出ること、英和辞書に無い語で注記つきの英英の語釈が出ること、単語帳に日本語の意味で保存されることを確かめた。詳細は [`docs/verification-log.md`](./verification-log.md) の「単語の日本語の意味（issue #34）」を参照。
- **つまずいたこと**:
  今ある辞書のテストの単語（`hello`、`i'm` など）は英和辞書にも載っているため、そのままでは英英辞書だけの動きを確かめられなくなった。`test_dictionary.py` では英和辞書を差し替え、実データは別のファイルでテストした。また、「同じ意味を 2 回出す」ようにわざと壊してもテストが通った。例の単語の意味が多く、件数を絞った時点で重なりが消えていたためで、意味の少ない単語に替えた。

## ログインして、単語帳と学習データを利用者ごとに分ける（PR #39）

- **日付**: 2026-11-23
- **issue**: [#37](https://github.com/kumashii/PBL-individual/issues/37)
- **プルリクエスト**: [#39](https://github.com/kumashii/PBL-individual/pull/39)（マージ済み、2026-11-23）
- **何をしたか**:
  Neon Auth でメールアドレスとパスワードのログインを入れた。パスワードはアプリで持たない。画面（Next.js）は `@neon/auth` で登録・ログイン・ログアウトをし、ログインしていなければどの画面もログイン画面に移す。API（FastAPI）はヘルスチェック以外をログイン必須にし、`Authorization: Bearer` の JWT を Neon Auth の公開鍵（JWKS）で確かめる。通行証が無い・改ざん・期限切れ・発行元違いは 401 にする。マイグレーション 0004 で `users` テーブルを作り、`sources` と `vocabulary_items` に持ち主の `user_id` を足した。一覧・詳細・保存・削除は自分のデータだけを扱い、他人のデータを ID で指定すると 404 にする。`APP_ENV` が `stg` / `prod` なのに `NEON_AUTH_BASE_URL` が無いときは、API を起動しない。既存のデータの扱い（マイグレーションで消す）、開発用のログイン省略（置かない）、メール確認（今は無し）は、オーナーに決めてもらった。ログイン画面は、Neon Auth の部品が Tailwind 前提のため自作した。要件定義書・設計書・ワークフロー・`AGENTS.md`・README を更新した。このファイルでは、PR #38 の節をマージ済みに直した。レビューを受けて、要件定義書と設計書の「公開するかは未確定」（TBD-005）の記述を、stg を公開してログイン必須にしたことに合わせて直した。取り込みの処理本体が入口に残っている点と、ログインのあとトップに戻る点は、この PR では直さない（オーナーの判断）。
- **追加したファイル**:
  - `backend/alembic/versions/0004_users_add_users_and_owner_columns.py`、`backend/app/api/deps.py`、`backend/app/services/auth.py`、`backend/app/services/sources.py`、`backend/tests/test_auth.py`
  - `frontend/src/app/api/auth/[...path]/route.ts`、`frontend/src/app/auth/sign-in/page.tsx`、`frontend/src/app/auth/sign-up/page.tsx`、`frontend/src/components/AuthForm.tsx`、`frontend/src/lib/auth/client.ts`、`frontend/src/lib/auth/server.ts`、`frontend/src/proxy.ts`
- **変更したファイル**:
  - `backend/app/api/dictionary.py`、`backend/app/api/sources.py`、`backend/app/api/vocabulary.py`、`backend/app/config.py`、`backend/app/main.py`、`backend/app/models.py`、`backend/app/services/vocabulary.py`、`backend/requirements.txt`、`backend/tests/conftest.py`、`backend/tests/test_sources.py`、`backend/tests/test_vocabulary.py`
  - `frontend/package.json`、`frontend/package-lock.json`、`frontend/src/app/globals.css`、`frontend/src/components/AppHeader.tsx`、`frontend/src/components/VocabularyProvider.tsx`、`frontend/src/lib/api.ts`
  - `docker-compose.yml`、`.env.example`、`AGENTS.md`、`README.md`
  - `docs/design.md`、`docs/requirements.md`、`docs/workflow-rules.md`、`docs/verification-log.md`、`docs/What_I_did.md`
- **なぜ**:
  stg を公開すると、誰が開いても同じ単語帳を見て書き換えられてしまうため（issue #37）。パスワードを自分で持つと漏えいの責任を負うので、ログインと通行証の発行は Neon Auth に任せた。
- **どう確かめたか**:
  型チェック（`tsc --noEmit`）と `pytest`（`230 passed, 1 warning`。ログインのテストを 44 件追加）が通ることを確認した。通行証の確認の処理を 16 通りわざと壊し、どれもテストが失敗することを確かめた。マイグレーションは開発用の DB に当て、戻して当て直せることを確かめた。手元の画面を stg の Neon Auth につなぎ、テスト用のアカウント 2 つで、登録・ログイン・ログアウト、本物の JWT で API が通ること、2 人のデータが分かれること（一覧に出ない、詳細と削除は 404、他人の行を出典にした保存は 400）を確かめた。オーナーが画面で、登録・ログイン・ログアウト、登録のあとにログイン画面で知らせること、ログイン中に戻るボタンでログイン画面に戻らないこと、片方のアカウントで保存した動画と単語がもう片方で見えないことを確かめた。詳細は [`docs/verification-log.md`](./verification-log.md) の「ログインと利用者ごとのデータ（issue #37）」を参照。
- **つまずいたこと**:
  本物の Neon Auth で確かめて、テストでは見つからなかった誤りが 3 つ見つかった。1 つ目は、画面が API に渡していた `getSession()` の `session.token` が、Cookie のキャッシュから返るときは JWT ではなくセッション ID だったこと。ドキュメントの記述を信じていた。JWT だけを返す `/api/auth/token` から取るように直した。2 つ目は、読むだけの API しか呼ばない人の `users` の行が、毎回取り消されていたこと。新しい行を flush したあとは `session.new` に残らないのに、それを見て確定するかを決めていた。テストは全リクエストが同じセッションを使うので、確定していない行も見えてしまい、気づけなかった。リクエストのあとに取り消してから確かめるテストに直した。3 つ目は、SDK が失敗を例外で返すため、パスワード違いでも「つながりませんでした」と出る作りになっていたこと。SDK を手元で動かして例外の形を確かめ、直した。さらに、オーナーの画面確認で 2 つ見つかった。1 つ目は、`authClient.token()` も、ブラウザにセッションのキャッシュがあると JWT の無いセッション情報を返し、ログインしても API が 401 になってログイン画面に戻されたこと。SDK を通さず `/api/auth/token` を直接呼ぶように直した。2 つ目は、Neon Auth が登録と同時にログインさせるため、何も出ないまま中に入り、登録できたのかわかりにくかったこと。オーナーの判断で、登録のあとはログイン画面で知らせ、ログイン中はログイン画面と登録画面を出さないようにした。また、`.env` を作るコマンドは秘密の文字列を含むため許可されず、オーナーの了承を得てから作った。

## PR で自動テストと型チェックを走らせる（PR #42）

- **日付**: 2026-11-23
- **issue**: [#41](https://github.com/kumashii/PBL-individual/issues/41)
- **プルリクエスト**: [#42](https://github.com/kumashii/PBL-individual/pull/42)（マージ済み、2026-11-23）
- **何をしたか**:
  GitHub Actions の CI（`.github/workflows/ci.yml`）を足した。`dev` / `main` 向けの PR と `dev` への push で走る。バックエンドは PostgreSQL 16 をサービスコンテナで立てて `pytest` をすべて流し、フロントエンドは `npm ci` のあと型チェック（`tsc --noEmit`）とビルド（`next build`）を走らせる。本物の秘密は使わず、ビルドにはダミーのログイン設定を渡す。同じ PR に続けて push したら古い実行は止め、無料枠を無駄にしない。あわせて、ログイン画面と登録画面を `force-dynamic` にした。README・workflow-rules（0.10）・設計書（0.17）に CI のことを書いた。このファイルでは、PR #39 の節をマージ済みに直した。
- **追加したファイル**:
  - `.github/workflows/ci.yml`
- **変更したファイル**:
  - `frontend/src/app/auth/sign-in/page.tsx`、`frontend/src/app/auth/sign-up/page.tsx`
  - `README.md`、`docs/design.md`、`docs/workflow-rules.md`、`docs/verification-log.md`、`docs/What_I_did.md`
- **なぜ**:
  これまでは PR の前に手元で `pytest` を回し、結果を PR に書くだけだった。回し忘れや、手元だけで通る状態に気づけない。レビューする人の手が減る時期でも、最低限のチェックが必ず走るようにしたかった（issue #41）。リポジトリは非公開なので、GitHub の無料枠の中で使う。
- **どう確かめたか**:
  CI と同じ条件（まっさらな Python 3.12 のコンテナと、別に立てた PostgreSQL 16）で `pytest` を流し、`230 passed, 1 warning` を確かめた。Node 22 のまっさらなコンテナで `npm ci`、型チェック、ビルドが通ることを確かめた。PR #42 の CI でも `230 passed` と型チェック・ビルドの成功を確かめ、わざと壊したコミットでは両方のジョブが失敗し、戻すと通ることを確かめた。1 回の実行は 2 つのジョブを合わせて 2 分弱。詳細は `docs/verification-log.md` の「CI（issue #41）」を参照。
- **つまずいたこと**:
  ダミーの設定でビルドすると、成功はするが、ログイン画面と登録画面でエラーのログが出た。Next.js がビルドのときに画面を前もって作ろうとし、ログイン中かを確かめる処理が Cookie を読もうとして、Neon Auth がそのときのエラーをログに出していた。動きに問題はないが、CI のログで本物のエラーと見分けにくくなるので、2 つの画面を毎回サーバーで描くと明示した。

## 変化形の単語でも日本語の意味を出す（PR #44）

- **日付**: 2026-11-23
- **issue**: [#43](https://github.com/kumashii/PBL-individual/issues/43)
- **プルリクエスト**: [#44](https://github.com/kumashii/PBL-individual/pull/44)（マージ済み、2026-11-23）
- **何をしたか**:
  英和辞書 EJDict にそのままの形で無い変化形（`failed`、`friends`、`working` など）を、語尾を外した元の形で引き直すようにした（`app/services/inflection.py`）。辞書 API の応答に `base_form`（元の形）と `inflection`（変化の名前）を足し、単語ポップアップに「**fail** の過去形・過去分詞」を出す。過去形・過去分詞では、「〜する」で終わる言い換えだけを「〜した」に変える。`-ed` / `-ing` では動詞の意味を前に出す。発音と英語の語釈は、押した語のまま引く。単語帳にも、画面と同じ形で保存する。見せ方と「〜した」に変える範囲は、オーナーと決めた。設計書（0.18）と README を更新した。検証ログには、PR #39 のマージ後に stg でログインを確かめた結果も書いた。このファイルでは、PR #42 の節をマージ済みに直した。
- **追加したファイル**:
  - `backend/app/services/inflection.py`、`backend/tests/test_inflection.py`
- **変更したファイル**:
  - `backend/app/services/dictionary.py`、`backend/app/services/ejdict.py`、`backend/app/schemas.py`、`backend/tests/test_dictionary.py`
  - `frontend/src/components/WordPopup.tsx`、`frontend/src/lib/api.ts`、`frontend/src/lib/dictionary.ts`、`frontend/src/app/globals.css`
  - `README.md`、`docs/design.md`、`docs/verification-log.md`、`docs/What_I_did.md`
- **なぜ**:
  EJDict は元の形（`fail`）は載せているが、規則どおりの変化形（`failed`）は載せていない。#34 の確認では、1 本の動画で 39 語の日本語が出ず、英語の説明だけになっていた（issue #43）。学習画面で一番よく触る部分なので、外部のサービスを使わずに直せる範囲で直した。「〜した」に変えるのを「〜する」だけにしたのは、ほかの動詞（行く → 行った、読む → 読んだ）は変わり方がばらばらで、機械的に変えると誤った日本語が出やすく、学習者に害が大きいため。
- **どう確かめたか**:
  型チェック（`tsc --noEmit`）と `pytest`（`267 passed, 1 warning`。変化形のテストを 37 件追加）が通ることを確認した。処理を 13 通りわざと壊し、どれもテストが失敗することを確かめた。#34 の動画で日本語が出なかった 39 語のうち、30 語で出るようになった。Claude in Chrome で手元の学習画面を操作し、`failed`・`worked`・`friends`・`running` のポップアップと、単語帳への保存を確かめた。オーナーも手元の画面で変化形の単語を押して確かめ、「〜した」と「〜る」が混ざる出方もこのままでよいとした。詳細は [`docs/verification-log.md`](./verification-log.md) の「変化形の単語の日本語の意味（issue #43）」を参照。
- **つまずいたこと**:
  最初は `died` が `dy`（ジスプロシウムの化学記号）になった。`-ied` を `-y` にする規則を、`-d` を外すだけの規則より先に試していたため。外すだけの候補を先にするように直した。また、`work` は名詞の意味が先に並ぶので、件数を絞ると `worked` に「仕事,労働」や「《複数形で》工場」と出た。〈U〉〈C〉の印だけでは名詞を見分けきれなかったので、意味の終わり方（日本語の動詞はう段の音で終わる）で動詞を見分け、前に出すようにした。わざと壊して確かめたとき、「母音も重なりとみなす」だけテストが通ったので、例の単語を替えた。

## 単語帳の単語をカードで復習する（PR #47）

- **日付**: 2026-11-23
- **issue**: [#45](https://github.com/kumashii/PBL-individual/issues/45)
- **プルリクエスト**: [#47](https://github.com/kumashii/PBL-individual/pull/47)（マージ済み、2026-11-23）
- **何をしたか**:
  復習画面（`/review`）を足した（FR-006）。単語帳の単語を 1 枚ずつカードで出し、表は単語と出てきたセリフ（単語を目立たせる）、めくると発音と意味を出す。「覚えた」「まだ」を押すと `POST /api/vocabulary/{id}/review` で記録して次へ進み、最後に「◯ 枚中 ◯ 枚を覚えた」を出す。次に開いたときは「まだ」と未回答の単語から出す。マイグレーション 0005 で `vocabulary_items` に `review_status`（unknown / learning / known）と `last_reviewed_at` を足した。キーボード（スペースでめくる、← まだ、→ 覚えた）でも操作できる。ヘッダーに「復習」を足した。単語帳の画面では、「覚えた」単語に印を付けた（オーナーの判断）。レビューを受けて、カードを押してもめくれるようにし、めくった直後の答えを受け付けない間はボタンを押せない見た目にし、1 枚答えるたびに単語帳の一覧を取り直すようにした。「覚えた / まだ」を記録すること、間隔反復は入れないことは、オーナーと決めた。要件定義書（0.7）・設計書（0.19）・README を更新した。このファイルでは、PR #44 の節をマージ済みに直した。
- **追加したファイル**:
  - `backend/alembic/versions/0005_vocabulary_review_add_review_columns.py`
  - `frontend/src/app/review/page.tsx`、`frontend/src/components/ReviewView.tsx`、`frontend/src/lib/review.ts`
- **変更したファイル**:
  - `backend/app/models.py`、`backend/app/schemas.py`、`backend/app/services/vocabulary.py`、`backend/app/api/vocabulary.py`、`backend/tests/test_vocabulary.py`、`backend/tests/test_auth.py`
  - `frontend/src/lib/api.ts`、`frontend/src/components/AppHeader.tsx`、`frontend/src/components/VocabularyList.tsx`、`frontend/src/app/globals.css`
  - `README.md`、`docs/requirements.md`、`docs/design.md`、`docs/verification-log.md`、`docs/What_I_did.md`
- **なぜ**:
  「字幕で出会う → 単語帳に保存 → 復習する」で、学習の流れを一周させるため（issue #45）。保存しただけでは見直す機会がなく、覚えたかどうかもわからない。締め切り（2026-12-03）前なので、間隔反復は入れず、「覚えた / まだ」の最後の答えだけを記録する小さな形にした。
- **どう確かめたか**:
  マイグレーション 0005 を当て、戻し、当て直せることと、既存の単語帳が残ることを確かめた。型チェック（`tsc --noEmit`）と `pytest`（`279 passed, 1 warning`。復習の API のテストを 12 件追加）が通ることを確認した。API の処理を 7 通りわざと壊し、どれもテストが失敗することを確かめた。画面側には自動テストの仕組みがまだ無いので、カードの並べ方などは Node で直接動かして 12 項目を確かめた。Claude in Chrome で手元の復習画面を通しで操作し、記録と「もう一度」の動きを確かめた。オーナーも手元で復習画面と単語帳の「覚えた」の印を確かめた。詳細は [`docs/verification-log.md`](./verification-log.md) の「復習カード（issue #45）」を参照。
- **つまずいたこと**:
  「確定しない」ようにわざと壊しても、テストが通った。テストでは全リクエストが同じ DB の接続を使うので、記録のあとに呼んだ一覧の API のログイン確認が確定していた。記録のすぐあとに取り消してから確かめる順番に直した（#37 と同じ落とし穴）。また、画面を操作して確かめたとき、「めくる」のボタンがそのまま「まだ」に入れ替わるため、ダブルクリックやスペースの 2 度押しで、裏を読む前に「まだ」が記録されるおそれに気づいた。ボタンを作り分け、めくった直後 0.4 秒は答えを受け付けないようにした。

## 左のメニューと広い画面に作り直す（PR #50）

- **日付**: 2026-11-23
- **issue**: [#48](https://github.com/kumashii/PBL-individual/issues/48)
- **プルリクエスト**: [#50](https://github.com/kumashii/PBL-individual/pull/50)（マージ済み、2026-11-23）
- **何をしたか**:
  画面の骨組みを、上のヘッダーから左のメニューに作り直した（案B）。オーナーと Claude の Design 画面でモックを何度か直し、形を決めた。メニューは開いた状態（説明付き）と畳んだ状態（アイコンだけ）を切り替えられ、畳んだときは「英」のマークにマウスを乗せると「開く」に変わる。開け閉めは、学習画面とほかの画面で分けてブラウザに覚えさせる（既定は学習画面だけ畳む）。狭い画面では上の 2 段に並べる。中身の幅を広げ、トップの 2 つの取り込みを横に並べ、単語帳のカードを 2 列にして高さをそろえ、復習のカードを大きくして進み具合の棒を足した。学習画面の見出しに「← トップに戻る」を置いた。機能の動きは変えていない。設計書（0.20）を更新した。このファイルでは、PR #47 の節をマージ済みに直した。
- **追加したファイル**:
  - `frontend/src/components/AppShell.tsx`
- **削除したファイル**:
  - `frontend/src/components/AppHeader.tsx`
- **変更したファイル**:
  - `frontend/src/app/layout.tsx`、`frontend/src/app/globals.css`、`frontend/src/components/SourceImportPanel.tsx`、`frontend/src/components/SubtitleFileImportForm.tsx`、`frontend/src/components/StudyView.tsx`、`frontend/src/components/VocabularyList.tsx`、`frontend/src/components/ReviewView.tsx`
  - `docs/design.md`、`docs/verification-log.md`、`docs/What_I_did.md`
- **なぜ**:
  画面の横の空白が多くもったいないことと、ヘッダーの「トップ」「単語帳」「復習」がわかりづらいことを、オーナーが直したいと考えたため（issue #48）。学習画面は動画と字幕を広く見せたいので、メニューを畳めるようにした。
- **どう確かめたか**:
  型チェック（`tsc --noEmit`）と `pytest`（`279 passed, 1 warning`）が通ることを確認した。Claude in Chrome で手元の 4 つの画面を開き、メニューの開け閉め、状態の記憶、各画面の並べ方を確かめた。狭い幅は、ページの中に幅 390px の枠を作って確かめた。オーナーも手元で、4 つの画面、メニューの開け閉めと状態の記憶、スマホの幅（Chrome の開発者ツール）、メニューを開いたまま狭くしたときの単語帳を確かめ、すべて問題なかった。詳細は [`docs/verification-log.md`](./verification-log.md) の「左のメニューと広い画面（issue #48）」を参照。
- **つまずいたこと**:
  モックは幅 1440px で描いたが、オーナーの Chrome の窓は幅 1083px だった。この幅では、トップの取り込みと単語帳のカードが 1 列になり、単語帳は全カードが一番高いカードに合わせられて下が大きく空いた。カードの最小の幅を 340px に下げて、この幅でも 2 列にした。狭い幅では、メニューの帯が 3 段になり、「単語帳」の文字が縦に折り返したので、2 段に組み直した。また、1 列のときに高さをそろえない設定が、CSS の書く順番の誤りで効いていなかった。レビューで、メニューを開いたまま少し狭い幅にすると単語帳の下に余白が出ないかを聞かれ、調べると出ていた。1 列かどうかを画面の幅で判断していたためで、単語帳の欄の幅で判断する（container query）ように直した。

## 字幕にネイティブ寄りのカタカナを振る（PR #51）

- **日付**: 2026-11-23
- **issue**: [#49](https://github.com/kumashii/PBL-individual/issues/49)
- **プルリクエスト**: [#51](https://github.com/kumashii/PBL-individual/pull/51)（マージ済み、2026-11-23）
- **何をしたか**:
  学習画面の字幕の欄に「カタカナ」のスイッチを足し、オンにすると字幕の英文の上に、ネイティブの話し方に近いカタカナの読みを振るようにした（FR-010）。読みは AI（Groq の無料枠、`openai/gpt-oss-120b`）に 20 行ずつまとめて頼み、`cue_katakana` に保存して使い回す。1 日の使用回数を `ai_usage_daily` で数え、上限（`GROQ_DAILY_REQUEST_LIMIT`、800）で止める（FR-012）。AI の答えのまとまりは本文の中の位置に直して保存し、画面では `<ruby>` で振る。まとまりの中の単語も、これまでどおり押すと意味が出る。見せ方と 20 行ずつ頼むことは、オーナーとモックで決めた。要件定義書（0.8）・設計書（0.21）・README を更新した。このファイルでは、PR #50 の節をマージ済みに直した。
- **追加したファイル**:
  - `backend/alembic/versions/0006_katakana_add_cue_katakana_and_ai_usage.py`、`backend/app/api/katakana.py`、`backend/app/services/katakana.py`、`backend/app/services/groq_client.py`、`backend/app/services/ai_usage.py`、`backend/tests/test_katakana.py`
  - `frontend/src/lib/katakana.ts`
- **変更したファイル**:
  - `backend/app/config.py`、`backend/app/models.py`、`backend/app/schemas.py`、`backend/app/main.py`、`backend/tests/conftest.py`、`backend/tests/test_auth.py`
  - `frontend/src/components/StudyView.tsx`、`frontend/src/components/CueList.tsx`、`frontend/src/lib/api.ts`、`frontend/src/app/globals.css`
  - `docker-compose.yml`、`.env.example`、`README.md`、`docs/requirements.md`、`docs/design.md`、`docs/verification-log.md`、`docs/What_I_did.md`
- **なぜ**:
  英語の聞き取りでは、単語ごとの読みより、つながりや弱く読む部分（make a → メイカ）がわかることが大事なため（issue #49）。辞書（CMUdict）の単語ごとの読みでは出せないので、オーナーの判断で AI に作らせることにした。無料枠は回数よりトークンが先に尽きるので、指示文を何度も送らずに済むよう 20 行ずつまとめ、作った読みは保存して二度と頼まない。
- **どう確かめたか**:
  実際の Groq で指示文を 4 回試し、答えの形とトークン数を確かめた（20 行で約 2,100 トークン、20 行とも本文に合った）。マイグレーション 0006 を当て、戻し、当て直せることを確かめた。型チェック（`tsc --noEmit`）と `pytest`（`321 passed, 1 warning`。42 件追加。テストでは本物の Groq を呼ばない）が通ることを確認した。処理を 12 通りわざと壊し、どれもテストが失敗することを確かめた。Claude in Chrome で手元の学習画面を操作し、スイッチ、読みの表示、単語の意味、オフに戻すことを確かめた。オーナーも実際の字幕で、スイッチで読みを出したり消したりできること、読みの表示、単語を押すと意味が出ること、「今日の AI 使用: n / 800 回」の表示を確かめ、すべて問題なかった。詳細は [`docs/verification-log.md`](./verification-log.md) の「字幕のネイティブ寄りのカタカナ（issue #49）」を参照。
- **つまずいたこと**:
  設計書にあった既定のモデル名 `gpt-oss-120b` は Groq では通らず、正しくは `openai/gpt-oss-120b` だった。動いているコンテナが古い既定のまま起動していたので、画面で最初に試したときは「つながりませんでした」になった。指示文は、決まりと例を足すとつながりが出たが、例の "don't know" につられて "Don't be" を「ドンノウ」とする誤りが出たので、例を入れ替えた。考える量を増やすと JSON の形を崩すことがあったので、少なめのままにした。テストでは、AI が単語を書き換えた答え（failed → fail）を、本文の一部として受け入れてしまう誤りが見つかり、単語の切れ目でしか区切らないようにした。また、手元の `.env` に本物のキーが入ったので、テストが本物の Groq を呼ばないよう、テストの準備でキーを空にした。

## 字幕の一文ごとの日本語訳（PR #53）

- **日付**: 2026-11-23
- **issue**: [#52](https://github.com/kumashii/PBL-individual/issues/52)
- **プルリクエスト**: [#53](https://github.com/kumashii/PBL-individual/pull/53)（マージ済み、2026-11-23）
- **何をしたか**:
  学習画面の字幕の欄に「日本語訳」のスイッチを足し、オンにすると字幕の英文の下に、一文ごとの日本語訳を出すようにした（FR-007）。訳はカタカナ（#49）と同じ AI（Groq、`openai/gpt-oss-120b`）に、カタカナとは別に 20 行ずつまとめて頼み、`cue_translations`（マイグレーション 0007）に保存して使い回す。字幕の行は文の途中で切れることがあるので、前後 2 行を文脈として添える。1 日の回数はカタカナと共通に数える。画面では、カタカナと訳で同じだった「保存済みを読み、残りを今の行から 20 行ずつ頼む」流れを `lib/aiLines.ts` にまとめ、両方から使うようにした。見せ方（スイッチを並べる、英文の下に小さく、両方オンなら 3 段、最初はオフ）と、カタカナとは別に頼むことは、オーナーとモックで決めた。要件定義書（0.9。TBD-003 を確定）・設計書（0.22）・README を更新した。このファイルでは、PR #51 の節をマージ済みに直した。
- **追加したファイル**:
  - `backend/alembic/versions/0007_translation_add_cue_translations.py`、`backend/app/api/translation.py`、`backend/app/services/translation.py`、`backend/tests/test_translation.py`
  - `frontend/src/lib/aiLines.ts`
- **変更したファイル**:
  - `backend/app/models.py`、`backend/app/schemas.py`、`backend/app/main.py`、`backend/tests/test_auth.py`
  - `frontend/src/components/StudyView.tsx`、`frontend/src/components/CueList.tsx`、`frontend/src/lib/api.ts`、`frontend/src/lib/katakana.ts`、`frontend/src/app/globals.css`
  - `README.md`、`docs/requirements.md`、`docs/design.md`、`docs/verification-log.md`、`docs/What_I_did.md`
- **なぜ**:
  英語の字幕だけでは意味がつかめないセリフがあり、オーナーが一文ごとの訳を見たいと考えたため（issue #52）。ただ、訳がいつも見えていると聞き取りの練習にならないので、カタカナと同じくスイッチで出したり消したりでき、最初はオフにした。カタカナと 1 回にまとめて頼まないのは、使わない方の分までトークンを使い、答えの形が崩れたときに両方作れなくなるため。
- **どう確かめたか**:
  実際の Groq で指示文を 2 回試した（20 行・前後の文脈つきで約 1,700〜1,800 トークン、3 秒）。マイグレーション 0007 を当て、戻し、当て直せることを確かめた。型チェック（`tsc --noEmit`）と `pytest`（`354 passed, 1 warning`。33 件追加。テストでは本物の Groq を呼ばない）が通ることを確認した。処理を 12 通りわざと壊し、どれもテストが失敗することを確かめた。Claude in Chrome で手元の学習画面を操作し、訳の表示、カタカナとの同時表示、単語の意味、再読み込みでスイッチが残ること、保存済みの訳では AI を呼ばないこと、オフに戻すことを確かめた。オーナーも手元の学習画面で、スイッチのオンとオフで訳が出たり消えたりすることを確かめた。詳細は [`docs/verification-log.md`](./verification-log.md) の「字幕の一文ごとの日本語訳（issue #52）」を参照。
- **つまずいたこと**:
  最初の指示文では、2 行にまたがる文で、前の行に次の行の分まで訳を入れてしまい、同じ意味が 2 行に出た。「次の行の分は次の行に残し、ほかの行の意味をくり返さない」を足すと分かれた。また、整形に prettier をかけたところ、このリポジトリでは使っていない幅で既存のファイルまで書き換わったので、元に戻して自分の変更だけを当て直した。手元の開発用の DB には YouTube の動画が無かったので、指示文の試しは自分で用意した 20 行の英文で行った。

## stg・本番でも YouTube の字幕を取り込めるようにする（PR #55）

- **日付**: 2026-11-24
- **issue**: [#54](https://github.com/kumashii/PBL-individual/issues/54)
- **プルリクエスト**: [#55](https://github.com/kumashii/PBL-individual/pull/55)（マージ済み、2026-11-24）
- **何をしたか**:
  stg で YouTube の動画を取り込むと「YouTube への接続が一時的に制限されています」と出て取り込めなかった。YouTube が、クラウドのサーバー（Render）の IP からの字幕の取得を断っているため。そこで、YouTube に断られたとき（`RequestBlocked`）だけ、字幕を代わりに取ってくれる外部サービス Supadata に頼むようにした（FR-001）。`mode=native` で、すでにある字幕だけを使い、AI での書き起こしはしない。英語以外の字幕が返ったら「英語の字幕がありません」にする。長い動画で 202 が返ったときは、60 秒まで待つ。Supadata の答え（字幕が無い、動画が無い、再生制限、月の回数切れ、その他）を、利用者向けの文に当てはめた。返ってきた字幕は、YouTube から直接取ったときと同じく一文ずつにまとめる。キー（`SUPADATA_API_KEY`）が無ければ今までどおりの動き。手元は断られないので Supadata を呼ばない。自動テストでは、手元の `.env` にキーがあっても本物を呼ばないようにした。Supadata を使う方針と無料プランは、オーナーと決めた。要件定義書（0.10）・設計書（0.23）・README・`.env.example` を更新した。このファイルでは、PR #53 の節をマージ済みに直した。
- **追加したファイル**:
  - `backend/app/services/supadata.py`、`backend/tests/test_supadata.py`
- **変更したファイル**:
  - `backend/app/services/youtube_transcript.py`、`backend/app/config.py`、`backend/tests/conftest.py`、`docker-compose.yml`、`.env.example`
  - `README.md`、`docs/requirements.md`、`docs/design.md`、`docs/verification-log.md`、`docs/What_I_did.md`
- **なぜ**:
  YouTube の動画で学ぶのがこのアプリの中心で、stg と本番でも取り込めないとアプリの趣旨が変わってしまうため（オーナーの判断、issue #54）。クラウドに置く限り、ほかのサーバーに移しても断られる。家庭用回線のプロキシは有料なので、無料プラン（月 100 回、カード不要、使い切っても課金されない）がある Supadata にした。個人で使う分には月 100 本で足りる。断られたときだけ頼むので、手元では回数を使わない。
- **どう確かめたか**:
  実装の前に、オーナーが発行したキーで、stg で断られた動画（`8R-sWjGS6GM`）を Supadata で取り、英語の字幕が 153 行、行ごとの時刻つきで返ることを確かめた。実装のあと、手元のコンテナから同じ動画を新しい処理で取り、153 行が 110 行の文にまとまること（YouTube から直接取ったときと同じ）を確かめた。`pytest`（`375 passed, 1 warning`。21 件追加。テストでは本物の Supadata を呼ばない）が通ることを確認した。処理を 15 通りわざと壊し、どれもテストが失敗することを確かめた。マージのあと、オーナーが Render の環境変数にキーを入れ、stg で同じ動画を取り込むと、110 行の字幕で学習画面が開いた（ログは `via=supadata`。PR #56 で記録）。詳細は [`docs/verification-log.md`](./verification-log.md) の「stg・本番での YouTube の字幕の取り込み（issue #54）」を参照。
- **つまずいたこと**:
  最初にテストを走らせたとき、既存のテスト（YouTube に断られたときの文を確かめるもの）が、手元の `.env` に入れた本物のキーで Supadata を 1 回呼んでいた。テストでは必ずキーを空にする共通の設定（`conftest.py`）を足して直した。また、作り始める前にオーナーに「クラウドからは YouTube に断られやすい」と伝えておくべきだった。ライブラリの説明書には書いてあったが、要件定義書の C-001 には「仕様変更で使えなくなるかもしれない」としか書いていなかった。


## カタカナ読みをオンにしても英文が崩れないようにする（PR #58）

- **日付**: 2026-11-29
- **issue**: [#57](https://github.com/kumashii/PBL-individual/issues/57)
- **プルリクエスト**: [#58](https://github.com/kumashii/PBL-individual/pull/58)（マージ済み、2026-11-29）
- **何をしたか**:
  学習画面でカタカナ読み（#49）をオンにすると、読みが英語より長い所で英文が横に押し広げられ（「it 100%,」のあとが大きく空く）、折り返した行の間隔も不揃いになっていた。読みを `<ruby>` で振るのをやめ、英文は読みが無いときと同じ並びのまま出し、読みは英文に重ねた別の層に置く `KanaText` を作った。描いたあとに各まとまりの位置を測って真上に置き、隣と重なれば左右にずらし、行に入りきらないときだけ、その行の読みを横に詰める。まとまりが折り返したときは、読みも語ごとに分けて、それぞれの行の上に出す（2 行目以降も「読み・英文・読み・英文」）。読みのある行もない行も行の高さをそろえ、「want.」の「.」だけが次の行に落ちないよう、空白で区切った 1 語の途中では折り返さないようにした。英文にマウスを置くと、そのまとまりに点線の下線が出る。単語を押すと意味が出る動作はそのまま。見せ方は、オーナーとモックで決めた。フロントエンドに自動テスト（Vitest と Testing Library）を入れ、CI でも走らせるようにした。設計書（0.24）・README を更新した。このファイルでは、PR #55 の節をマージ済みに直した。
- **追加したファイル**:
  - `frontend/src/components/KanaText.tsx`、`frontend/src/components/CueList.test.tsx`、`frontend/src/lib/katakana.test.ts`、`frontend/vitest.config.mts`
- **変更したファイル**:
  - `frontend/src/components/CueList.tsx`、`frontend/src/lib/katakana.ts`、`frontend/src/app/globals.css`、`frontend/package.json`、`frontend/package-lock.json`
  - `.github/workflows/ci.yml`、`README.md`、`docs/design.md`、`docs/verification-log.md`、`docs/What_I_did.md`
- **なぜ**:
  `<ruby>` は、上の読みが下の英語より長いと、英語のほうを広げて幅を合わせる仕組みのため、読みの長さで英文の字の間隔が変わってしまう（issue #57）。英文を読むためのアプリなので、読みのほうを動かし、英文は一切動かさないことにした。オーナーは、読みを英文の下の別の段にまとめる案ではなく、これまでどおり英語の上に振ることを選んだ。完了条件に自動テストがあり、フロントエンドにはまだテストの道具が無かったので、無料の Vitest を開発用に足した。
- **どう確かめたか**:
  `npm test`（Vitest、`11 passed`。読みの置き場所と分け方の計算、読みのオン・オフで英文の中身と押せる単語が変わらないこと、`<ruby>` を使わないこと、読みがオンでも単語を押すと意味を引くこと）、型チェック（`tsc --noEmit`）、`docker compose exec backend pytest`（`375 passed, 1 warning`。バックエンドは変えていない）が通ることを確認した。処理を 6 通りわざと壊し、どれもテストが失敗することを確かめた。Claude in Chrome で手元の学習画面を操作し、広い幅と狭い幅で、英文の間隔が変わらないこと、折り返した行も読み・英文の順に並ぶこと、わざと長くした読みが欄からはみ出さないこと、日本語訳と同時にオンでも崩れないこと、単語を押すと意味が出ることを確かめた。PR のあと、オーナーのスクショと同じ動画（`8R-sWjGS6GM`、110 行）を手元に取り込み、カタカナと日本語訳をオンにして 01:22 の行を見た。「it 100%,」のあとは空かず、長い読みも収まったが、「want.」の「.」だけが次の行に落ちていたので直し、読み込み直して直ったことを確かめた。オーナーも手元で動きを確かめ、問題なかった（2026-11-29）。詳細は [`docs/verification-log.md`](./verification-log.md) の「カタカナ読みで英文が崩れないこと（issue #57）」を参照。
- **つまずいたこと**:
  自動テストの画面（jsdom）は、文字の位置や幅を測れない。そこで、置き場所の計算を純粋な関数（`placeKanaLabels`、`splitKanaByLines`）に分けてテストし、画面の部品のテストでは、英文の中身と単語の動作だけを確かめた。また、わざと壊す確認で、読みを欄の右端から左へ戻す処理と、読みの区切りと語の数が合わないときの処理を消しても、最初のテストは通ってしまった。その 2 つを確かめるテストを足した。

## 単語帳と復習が空のときの画面を見やすくする（PR #60）

- **日付**: 2026-11-29
- **issue**: [#59](https://github.com/kumashii/PBL-individual/issues/59)
- **プルリクエスト**: [#60](https://github.com/kumashii/PBL-individual/pull/60)（マージ済み、2026-11-29）
- **何をしたか**:
  単語帳と復習が空のとき、1 行の文の末尾にブラウザ標準の紫の下線リンク「トップで字幕を選ぶ」が付いているだけだった。空の案内の部品 `EmptyState` を作り、単語帳と復習の両方で使うようにした。真ん中に、目印の絵、言い切りの見出し（「単語帳はまだ空です」「復習する単語がまだありません」）、短い説明、1・2・3 の手順（字幕を選ぶ → 単語を押す → 保存する）、トップへ進む緑のボタンを並べる。手順は広い幅では横に 3 つ、狭い幅では縦に並ぶ。単語が 1 語でもあれば、これまでどおりの画面を出す。見せ方は、オーナーがモックの 2 案から案A（真ん中寄せ）を選んだ。設計書（0.25）を更新した。このファイルでは、PR #58 の節をマージ済みに直した。
- **追加したファイル**:
  - `frontend/src/components/EmptyState.tsx`、`frontend/src/components/EmptyState.test.tsx`
- **変更したファイル**:
  - `frontend/src/components/VocabularyList.tsx`、`frontend/src/components/ReviewView.tsx`、`frontend/src/app/globals.css`
  - `docs/design.md`、`docs/verification-log.md`、`docs/What_I_did.md`
- **なぜ**:
  空の画面は、次に何をすればいいかを伝えるのが役目なのに、手順が文に埋もれ、リンクも目立たなかったため（issue #59、オーナーの指摘）。単語帳と復習で単語を集める手順は同じなので、部品を 1 つにし、見出しと説明だけを変えた。
- **どう確かめたか**:
  `npm test`（Vitest、`17 passed`。6 件追加。空のときに見出し・3 つの手順・トップへの緑のボタンが出ること、単語が 1 語でもあれば出ないこと、読み込み中と一覧を取れなかったときは出ないこと）と型チェック（`tsc --noEmit`）が通ることを確認した。処理を 7 通りわざと壊し、どれもテストが失敗することを確かめた。バックエンドは変えていない。Claude in Chrome で手元の単語帳と復習の画面を見て、広い幅と狭い幅での並び、ボタンでトップに移ること、単語があるときはこれまでどおりの一覧が出ることを確かめた。オーナーも確かめ、問題なかった（2026-11-29）。詳細は [`docs/verification-log.md`](./verification-log.md) の「単語帳と復習が空のときの案内（issue #59）」を参照。
- **つまずいたこと**:
  手元の単語帳には単語が 3 語あり、空の画面を出すために消すと、オーナーのデータが無くなる。そこで、確認の間だけ、手元のコードで一覧を空にして画面を見て、終わったら元に戻した（コミットには入っていない）。また、狭い幅では手順のカード 3 枚が枠からはみ出した。案内は grid で真ん中にそろえていたので、列の幅が中身（カード 3 枚分）に合わせて広がっていた。列の幅を枠に合わせる指定（`minmax(0, 1fr)`）を足して直した。

## トップの取り込みカードの見た目を整える（PR #63）

- **日付**: 2026-11-29
- **issue**: [#61](https://github.com/kumashii/PBL-individual/issues/61)
- **プルリクエスト**: [#63](https://github.com/kumashii/PBL-individual/pull/63)（マージ済み、2026-11-29）
- **何をしたか**:
  トップの「YouTube から学ぶ」「字幕ファイルを読み込む」の 2 枚のカードを作り直した。見出しを 1 段にし（今までは太字の見出しの下に、太字のラベルが重なっていた）、左に小さな印（赤い YouTube のマーク、青い線のファイルの絵。どちらも地の色なし）を付けて、「YouTube の動画から」「字幕ファイルから」にした。2 枚の高さと、取り込むボタンの位置をそろえた。カードの下の説明文 2 つと、「または動画 ID」を外した（11 文字の動画 ID だけを貼っても、これまでどおり取り込める）。字幕ファイルは、ブラウザ標準のファイル選択を見えなくして点線の枠にし、枠へのドラッグ＆ドロップでも「ファイルを選ぶ」ボタンでも選べるようにした。選んだあとは、ファイル名と大きさと「選び直す」を枠の中に出す。形式や大きさが違うファイルは、選んだその場で枠の中に理由を出し、取り込めないようにした（今までは「取り込む」を押してから、上の帯に出ていた）。見せ方は、オーナーがモックを何度か見て決めた。あわせて、設計書とコードのコメントで、モックの選択肢の呼び名で書いていた所（issue #48、#59）を、形の説明に言い換えた（オーナーの指示）。設計書（0.26）を更新した。このファイルでは、PR #60 の節をマージ済みに直した。
- **追加したファイル**:
  - `frontend/src/components/ImportForms.test.tsx`
- **変更したファイル**:
  - `frontend/src/components/YoutubeImportForm.tsx`、`frontend/src/components/SubtitleFileImportForm.tsx`、`frontend/src/components/AppShell.tsx`（コメントだけ）、`frontend/src/app/globals.css`
  - `docs/design.md`、`docs/verification-log.md`、`docs/What_I_did.md`
- **なぜ**:
  ブラウザ標準の灰色の「ファイルを選択」が、ほかの部品から浮いて見え、2 枚のカード全体も、見出しが 2 段重なっていて見づらかったため（issue #61、オーナーの指摘）。説明文と「または動画 ID」は、なくても分かるのでオーナーの判断で外した。もとの issue の範囲は「ファイルを選ぶ部分」だけだったが、オーナーの判断で 2 枚のカード全体に広げ、issue も書き換えた。
- **どう確かめたか**:
  `npm test`（Vitest、`32 passed`。15 件追加。何も選んでいないとき、「ファイルを選ぶ」で選ぶ画面を開くこと、選んだとき・ドロップしたときの表示、ドラッグ中の表示、形式・大きさが違うときのエラーと取り込めないこと、選び直すとエラーが消えること、取り込みの成功で元に戻ること・失敗で残ること、ほかの取り込み中はドロップを受け付けないこと、説明文と「または動画 ID」が出ないこと、動画 ID だけでもそのまま渡すこと、大きさの書き方）と型チェック（`tsc --noEmit`）が通ることを確認した。処理を 7 通りわざと壊し、どれもテストが失敗することを確かめた。バックエンドは変えていない。Claude in Chrome で手元のトップ画面を見て、広い幅と狭い幅での並び、ドラッグ中・形式が違うファイル・正しいファイルをドロップしたときの見え方を確かめた。詳細は [`docs/verification-log.md`](./verification-log.md) の「トップの取り込みカード（issue #61）」を参照。
- **つまずいたこと**:
  わざと壊して確かめる手順で、壊したファイルを `git checkout` で戻そうとしたが、そのファイルはまだコミットしていない書き換えの途中だったので、戻すと書き換えた中身まで消えるところだった（安全確認で止められた）。コピーを取ってから壊し、コピーで戻すようにした。また、画面でドロップを試すときは、ファイルを選ぶ画面を自動では操作できないので、ブラウザの中で作ったファイルを枠に落とす操作をスクリプトで起こして確かめた。

## アプリのアイコンを決めて、タブ・ホーム画面・ヘッダーに出す（PR #64）

- **日付**: 2026-11-29
- **issue**: [#62](https://github.com/kumashii/PBL-individual/issues/62)
- **プルリクエスト**: [#64](https://github.com/kumashii/PBL-individual/pull/64)（マージ済み、2026-11-30）
- **何をしたか**:
  アプリのアイコンを、ヘッドホンをした茶色のクマの顔（ヘッドホンはアプリの緑）にした。元の絵を SVG（`frontend/src/app/icon.svg`）で描き、Next.js の決まりに沿って `app/` に置いて、ブラウザのタブに出るようにした。ホーム画面に追加したとき用の `apple-icon.png`（180px、白い地）と、古いブラウザ用の `favicon.ico`（16・32・48px）は、元の絵からスクリプト（`frontend/scripts/make-icons.mjs`）で作った。ヘッダーとメニューには、同じ絵を部品 `AppMark` で出す。メニューを開いたときはアプリ名の左に、畳んだときは左上に（これまでの緑の地の「英」の代わりに）出し、ログインしていないときのヘッダーにも出す。ログインしていないとアイコンのファイルまでログイン画面へ回されていたので、`proxy.ts` で確かめない対象に足した。絵柄は、オーナーがモックで記号の案とキャラクターの案を見たうえでクマを選び、クマ 10 通りの中からヘッドホンのクマに決めた。設計書（0.27）を更新した。このファイルでは、PR #63 の節をマージ済みに直した。
- **追加したファイル**:
  - `frontend/src/app/icon.svg`、`frontend/src/app/apple-icon.png`、`frontend/src/app/favicon.ico`
  - `frontend/src/components/AppMark.tsx`、`frontend/src/components/AppMark.test.tsx`
  - `frontend/scripts/make-icons.mjs`
- **変更したファイル**:
  - `frontend/src/components/AppShell.tsx`、`frontend/src/app/globals.css`、`frontend/src/proxy.ts`
  - `docs/design.md`、`docs/verification-log.md`、`docs/What_I_did.md`
- **なぜ**:
  専用のアイコンが無く、タブにはブラウザ標準の絵が出ていたため（issue #62）。費用をかけず、著作権の心配もないよう、素材を使わずに円と線だけで描いた。字体に頼ると端末によって形が変わるので、字は使っていない。ヘッダーの絵を `icon.svg` の読み込みにせず部品にしたのは、Next.js がアイコンに付けるアドレスに頼らず、読み込みも増やさないため。2 つが食い違わないことはテストで確かめる。
- **どう確かめたか**:
  `npm test`（Vitest、`37 passed`。5 件追加。部品の絵が `icon.svg` と同じであること、飾りとして読み上げないこと、PNG が 180px・ICO が 16・32・48px であること、ログイン前のヘッダーとメニュー（開いた状態の名前の横、畳んだときのボタン）にマークが出ること）、型チェック（`tsc --noEmit`）、本番用のビルド（`next build`）、`docker compose exec backend pytest`（`375 passed, 1 warning`。バックエンドは変えていない）が通ることを確認した。処理を 5 通りわざと壊し、どれもテストが失敗することを確かめた。Claude in Chrome で手元の画面を見て、メニューの開いた状態・畳んだ状態・狭い幅でのクマの出方と、3 つのアイコンのファイルがログインなしで返ることを確かめた。タブとホーム画面での実際の見え方は、stg でオーナーが確かめる。詳細は [`docs/verification-log.md`](./verification-log.md) の「アプリのアイコン（issue #62）」を参照。
- **つまずいたこと**:
  ログイン画面の HTML にはアイコンの指定が出ていたのに、ログインせずに `icon.svg` を取ると、ログイン画面へ転送されていた。ログインの見張り（`proxy.ts`）が、`favicon.ico` 以外のファイルをすべて確かめていたためで、アイコンの 2 つのファイルを外して直した。また、本番用のビルドを手元で試すとき、手元の `.next` は動いている開発サーバーと共有しているので、壊さないようコピーした場所でビルドした。テストでは、jsdom の上だと `import.meta.url` がファイルの住所にならず、アイコンのファイルを読めなかったので、テストを走らせる場所から指すようにした。

## YouTube の別の断られ方でも Supadata に頼む（PR #67）

- **日付**: 2026-12-06
- **issue**: [#66](https://github.com/kumashii/PBL-individual/issues/66)
- **プルリクエスト**: [#67](https://github.com/kumashii/PBL-individual/pull/67)（マージ済み、2026-12-06）
- **何をしたか**:
  本番で YouTube の字幕を取り込むと失敗し、Supadata にも回っていなかった。YouTube の断り方が、これまで Supadata に回していた `RequestBlocked` ではなく `YouTubeRequestFailed`（YouTube がエラーの応答を返す）だったため。`backend/app/services/youtube_transcript.py` で、`YouTubeRequestFailed` のときも Supadata に頼むようにした。キーが無いときは、これまでと同じ「字幕を取得できませんでした」の文を返す。動画が無い・字幕が無効など理由がはっきりした断りと、通信そのものの失敗では、これまでどおり頼まない。設計書（0.28）を更新した。このファイルでは、PR #64 の節をマージ済みに直した。
- **追加したファイル**:
  - なし
- **変更したファイル**:
  - `backend/app/services/youtube_transcript.py`、`backend/tests/test_supadata.py`
  - `docs/design.md`、`docs/verification-log.md`、`docs/What_I_did.md`
- **なぜ**:
  本番（クラウドのサーバー）で YouTube の字幕を取り込めるようにするため（issue #66、#54 の続き）。通信そのものの失敗（つながらない、30 秒待っても返らない）は、issue では「検討する」としていた。YouTube に断られたのではなく、すでに 30 秒待ったあとにさらに Supadata を待たせることになるので、今回は頼まないことにした。本番でこの失敗が続くようなら、別に考える。
- **どう確かめたか**:
  `docker compose exec backend pytest`（`381 passed, 1 warning`。`test_supadata.py` に 7 件追加。`YouTubeRequestFailed` でキーがあれば Supadata が呼ばれること、キーが無ければこれまでと同じ文が出ること、動画が無い・字幕が無効・英語の字幕が無い・再生の制限・通信の失敗では呼ばれないこと。前からあった「動画が無いときは呼ばない」の 1 件は、新しいテストにまとめた）が通ることを確認した。処理を 4 通りわざと壊し、どれもテストが失敗することを確かめた。フロントエンドは変えていない。手元は家庭の回線で YouTube に断られないので、取り込み（ログに `via=supadata` が出ること）は、stg では `dev` にマージしたあと、本番では `main` へのリリースのあとに確かめる。詳細は [`docs/verification-log.md`](./verification-log.md) の「YouTube の別の断られ方でも Supadata に頼む（issue #66）」を参照。
- **つまずいたこと**:
  なし。原因は issue に書かれていたログ（`reason=YouTubeRequestFailed` があり、`via=supadata` が無い）から、そのまま突き止められた。

## 学習画面の字幕の欄の上まわりを整える（PR #69）

- **日付**: 2026-12-06
- **issue**: [#68](https://github.com/kumashii/PBL-individual/issues/68)
- **プルリクエスト**: [#69](https://github.com/kumashii/PBL-individual/pull/69)（マージ済み、2026-12-06）
- **何をしたか**:
  学習画面の字幕の欄の上にあった、黄色い注意書きの帯、AI が混み合ったときの赤い帯（カタカナと日本語訳の両方がオンだと 2 つ）、灰色の操作説明をやめた。今日の AI の使用回数は、スイッチの下の右端に `AI 12/800` と小さく出す（上限の 8 割で琥珀色、上限で赤）。混み合ったときは、頼んでいる最初の行に「AI が混み合っているので、少し待っています…」と 1 つだけ出す。上限に達した・つながらないなど本当に失敗したときは、これまでどおり赤い帯で出す。見せ方は、オーナーがモックの 3 案から「AI の回数を右端に小さく出し、操作説明は消す」形を選んだ。AI の「目安です」の注意書きも、オーナーの判断で消したので、要件定義書（0.11）から外した。設計書（0.29）も更新した。このファイルでは、PR #67 の節をマージ済みに直した。
- **追加したファイル**:
  - `frontend/src/components/AiUsageCounter.tsx`、`frontend/src/components/AiUsageCounter.test.tsx`、`frontend/src/lib/aiLines.test.ts`
- **変更したファイル**:
  - `frontend/src/lib/aiLines.ts`、`frontend/src/components/CueList.tsx`、`frontend/src/components/CueList.test.tsx`、`frontend/src/components/StudyView.tsx`、`frontend/src/app/globals.css`
  - `docs/requirements.md`、`docs/design.md`、`docs/verification-log.md`、`docs/What_I_did.md`
- **なぜ**:
  字幕の上の情報が目立ちすぎて、字幕を読むことに集中しにくかったため（issue #68）。混み合いは少し待てば続くので、エラーと同じ赤い帯で出すと、壊れたように見えていた。
- **どう確かめたか**:
  `npx tsc --noEmit` と `npx vitest run`（`44 passed`。7 件追加。混み合いでは待ちになり赤い帯の文は出ないこと、本当の失敗ではエラーの文が出ること、待ちの文は読みと訳の両方が待っていても 1 行にだけ出ること、回数の色が 8 割と上限で変わること）が通ることを確認した。処理を 4 通りわざと壊し、どれもテストが失敗することを確かめた。PC とスマホの幅での見た目は、オーナーに確かめてもらう。詳細は [`docs/verification-log.md`](./verification-log.md) の「学習画面の字幕の欄の上まわり（issue #68）」を参照。
- **つまずいたこと**:
  なし。

## リリース PR のテンプレートと、本番環境の docs（PR #70）

- **日付**: 2026-12-06
- **issue**: [#8](https://github.com/kumashii/PBL-individual/issues/8)
- **プルリクエスト**: [#70](https://github.com/kumashii/PBL-individual/pull/70)（マージ済み、2026-12-06）
- **何をしたか**:
  `dev` → `main` のリリース PR のテンプレート（`.github/PULL_REQUEST_TEMPLATE/release.md`）を作った。概要、含まれる変更、DB マイグレーション、環境変数の変更、マージ前後の確認を書く形で、最初のリリース PR #65 の説明をもとにした。設計書 1.2 に、stg と本番の置き場所（Vercel・Render・Neon のどれをどのブランチにつないでいるか）を表で書き、TBD-005 と秘密情報の置き方を直した（設計書 0.30、要件定義書 0.12）。あわせて、レポートの提出期限が 2026-12-09 に延びたことを、要件定義書・設計書・workflow-rules に書いた。
- **追加したファイル**:
  - `.github/PULL_REQUEST_TEMPLATE/release.md`
- **変更したファイル**:
  - `docs/requirements.md`、`docs/design.md`、`docs/workflow-rules.md`、`docs/verification-log.md`、`docs/What_I_did.md`
- **なぜ**:
  #8 の「やること」のうち、リリース PR のテンプレートが残っていたため。本番環境は 2026-12-03 に作ったが、docs は「本番の構成は決まったら追記する」のままだった。
- **どう確かめたか**:
  docs とテンプレートだけの変更で、コードは変えていない。Render の本番の API の設定（ブランチが `main`、自動デプロイが「コミットのたび」）を管理画面で確かめた。`main` に push したときに本番に自動で入ることは、次のリリース PR で確かめる。詳細は [`docs/verification-log.md`](./verification-log.md) の「本番の自動デプロイの設定（#8）」を参照。
- **つまずいたこと**:
  なし。

## 大事な流れを 1 本だけ E2E で確かめる（PR #71）

- **日付**: 2026-12-06
- **issue**: [#40](https://github.com/kumashii/PBL-individual/issues/40)
- **プルリクエスト**: [#71](https://github.com/kumashii/PBL-individual/pull/71)（マージ済み、2026-12-07）
- **何をしたか**:
  Playwright で、動いている stg を相手に、ログイン → 字幕ファイルの取り込み → 学習画面 → 単語（`window`）を押して意味を出す → 単語帳に保存 → 単語帳に出る、を 1 本の E2E にした。`e2e/` に、`frontend/` とは別の `package.json` で置いた。字幕ファイルは、自分で書いた短い英文 3 行（`e2e/fixtures/e2e-sample.srt`）。ログインは本物の Neon Auth、辞書も本物を使い、カタカナと日本語訳はオンにしない（オフであることも確かめる）。ログインの値は GitHub Secrets の `E2E_USER_EMAIL` / `E2E_USER_PASSWORD` から読み、空ならスキップにした。Render の起動待ちに合わせ、API を待つ所は 2 分、1 本は 5 分まで待つ。最後に、保存した単語と取り込んだ字幕を消す。前の回の残りも始めに消す。字幕を消す API が無かったので、`DELETE /api/sources/{source_id}` をバックエンドに足した（字幕の行・読み・訳は一緒に消え、単語帳の語は出典だけ空にして残す）。GitHub Actions（`.github/workflows/e2e.yml`）で、`dev` / `main` 向けの PR と手動のときに走らせる。設計書（0.31）・workflow-rules（0.12）・README を更新した。このファイルでは、PR #70 の節をマージ済みに直した。
- **追加したファイル**:
  - `e2e/package.json`、`e2e/package-lock.json`、`e2e/tsconfig.json`、`e2e/.gitignore`、`e2e/playwright.config.ts`、`e2e/tests/study-flow.spec.ts`、`e2e/fixtures/e2e-sample.srt`
  - `.github/workflows/e2e.yml`
- **変更したファイル**:
  - `backend/app/api/sources.py`、`backend/app/services/sources.py`、`backend/app/schemas.py`、`backend/tests/test_sources.py`、`backend/tests/test_auth.py`
  - `README.md`、`docs/design.md`、`docs/workflow-rules.md`、`docs/verification-log.md`、`docs/What_I_did.md`
- **なぜ**:
  字幕の取り込みから単語の保存までを、手で何度も確かめていたため（issue #40 の着手の条件）。オーナーの指示で、相手を stg、ログインと辞書を本物にした。
- **どう確かめたか**:
  `docker compose exec backend pytest`（`386 passed, 1 warning`。5 件追加。字幕を消すと字幕の行が消えて単語帳の語は出典だけ空になること、無い ID・他人の ID は 404 で消えないこと、UUID でない ID は 400、通行証なしは 401）が通ることを確認した。削除の処理を 2 通りわざと壊し、どちらもテストが失敗することを確かめた。E2E は、ログインの値を渡さないとスキップになること（`1 skipped`）、無いアカウントで stg にログインすると「ログインできませんでした: メールアドレスかパスワードが違います。」で失敗することを、手元から確かめた。オーナーが stg に E2E 専用のアカウントを作って Secrets に入れたあと（2026-12-07）、PR の GitHub Actions で流れが最後まで通った（`1 passed`、14.5 秒）。テストの中で単語帳への保存（`POST /api/vocabulary`）を止める一時的なコミットでは、「単語帳に保存する」の段で失敗することを確かめ、そのコミットは revert した。詳細は [`docs/verification-log.md`](./verification-log.md) の「E2E（issue #40）」を参照。
- **つまずいたこと**:
  失敗したときに Playwright が残す `error-context.md` に、入力欄の値としてパスワードがそのまま書かれていた。trace と HTML のレポートを作らず、CI では `test-results/` のうち画面の写真（`.png`）だけをアップロードすることにした。ログインの失敗を見分けるのに `role="alert"` を使うと、Next.js の画面移動の読み上げ欄（これも `role="alert"`）に当たり、空の文で失敗したので、アプリの赤い帯（`.notice-error`）を見るようにした。本物のアカウントで走らせると、取り込みは成功したのに成功の帯が見つからなかった。画面はログインの情報を読み終えるとメニュー付きの形に組み直し、中の画面の状態が消える。E2E が読み終わる前に取り込んでいたので、左のメニューが出てから操作するようにした（アプリ側の動きは、この PR では直していない）。

## 取り込んだ直後に、成功の帯が消えることがある不具合を直す（PR #73）

- **日付**: 2026-12-07
- **issue**: [#72](https://github.com/kumashii/PBL-individual/issues/72)
- **プルリクエスト**: [#73](https://github.com/kumashii/PBL-individual/pull/73)（マージ済み、2026-12-07）
- **何をしたか**:
  全画面の骨組み（`AppShell`）は、ログインの確認が終わるまではヘッダーだけの形、終わるとメニュー付きの形で、各画面の中身を別の場所に置いていた。React は置き場所が変わると中身を作り直すので、確認が終わる前に字幕を取り込むと、「◯件の字幕を保存しました」の帯、「学習を始める」、選んだファイルや入力途中の URL が消えていた（データは保存されていた）。中身は、メニューの有り無しにかかわらず同じ入れ物の同じ位置に置き、入れ替えるのはヘッダーとメニューだけにした。メニューが無いときの入れ物は `display: contents` にして、見た目は変えていない。設計書（0.32）を更新した。このファイルでは、PR #71 の節をマージ済みに直した。
- **追加したファイル**:
  - `frontend/src/components/AppShell.test.tsx`
- **変更したファイル**:
  - `frontend/src/components/AppShell.tsx`、`frontend/src/app/globals.css`
  - `docs/design.md`、`docs/verification-log.md`、`docs/What_I_did.md`
- **なぜ**:
  PR #71 の E2E を本物のアカウントで走らせたときに見つかった（人より速く操作したため）。回線やログインの確認が遅いときは、人の操作でも起きうる。
- **どう確かめたか**:
  `npx tsc --noEmit` と `npx vitest run`（`48 passed`。`AppShell.test.tsx` に 4 件追加。ログインの確認が後から終わっても・ログアウトしても中身の状態が残ること、メニューが無いときの入れ物の形、ログイン画面ではメニューを出さないこと）が通ることを確認した。直す前のコードでは 4 件とも失敗した。手元のログイン画面を、直す前と後で PC とスマホの幅で撮り、画像が完全に同じであることを確かめた。取り込み直後に帯が残ることの画面での確認は、stg に入ったあとに行う。詳細は [`docs/verification-log.md`](./verification-log.md) の「取り込んだ直後に成功の帯が消える不具合（issue #72）」を参照。
- **つまずいたこと**:
  なし。

## E2E から「左のメニューが出るまで待つ」を外す（PR #75）

- **日付**: 2026-12-07
- **issue**: [#72](https://github.com/kumashii/PBL-individual/issues/72)
- **プルリクエスト**: [#75](https://github.com/kumashii/PBL-individual/pull/75)（マージ済み、2026-12-08）
- **何をしたか**:
  PR #71 の E2E には、ログインの直後と画面の読み直しの直後に、「ログアウト」のボタン（左のメニュー）が出るまで待つ手順を入れていた。#72 の不具合（ログインの確認が終わると画面の中身が作り直される）を避けるための回り道だった。PR #73 で不具合を直したので、この待ちを外した。待たずに取り込んでも帯と「学習を始める」が残れば、#72 が直ったことを E2E でも確かめられる。
- **変更したファイル**:
  - `e2e/tests/study-flow.spec.ts`
  - `docs/What_I_did.md`
- **なぜ**:
  issue #72 の完了条件の 1 つ。待ちを残したままだと、同じ不具合が戻っても E2E が気づかない。
- **どう確かめたか**:
  `e2e` で `npx tsc --noEmit` が通ることを確認した。待ちを外した E2E が stg を相手に通るかは、この PR の GitHub Actions（e2e）で確かめる。stg には PR #73 の修正がもう入っている。
- **つまずいたこと**:
  なし。

## プロフィール画面で、表示名と学習の記録を見られるようにする（PR #78）

- **日付**: 2026-12-08
- **issue**: [#76](https://github.com/kumashii/PBL-individual/issues/76)
- **プルリクエスト**: [#78](https://github.com/kumashii/PBL-individual/pull/78)（マージ済み、2026-12-08）
- **何をしたか**:
  プロフィール画面（`/profile`）を作った（FR-013）。`users` に表示名の列 `display_name`（20 文字まで）を足し（マイグレーション 0008）、`GET` / `PUT /api/profile` で、ログイン中の本人の表示名を読み書きできるようにした。前後の空白を除いて 1〜20 文字で、空・長すぎる・改行入りの名前は理由を返して保存しない。画面でも送る前に同じ決まりで確かめ、同じ言葉を出す。学習の記録は、今ある単語帳の行（保存した日時と復習の最後の答え）から数える。単語帳の単語数、復習した単語数（一度でも答えた数）、覚えた・まだの数、単語帳の中身の割合の帯、最近 8 週の保存数の棒グラフと、単語帳の単語数の折れ線グラフを出す。週は日本時間の月曜日から数える。新しい記録の表は足していない。プロフィールへは、左のメニューの一番下（頭文字の丸、表示名、メールアドレス、「›」）から入る。見せ方は、オーナーがモックで決めた（メニューの項目には並べない、名前を大きく見せる形、グラフを足して統計のページのようにする、軸の書き方）。要件定義書（0.13）・設計書（0.33）・README を更新した。
- **追加したファイル**:
  - `backend/alembic/versions/0008_profile_add_display_name.py`、`backend/app/api/profile.py`、`backend/app/services/profile.py`、`backend/tests/test_profile.py`
  - `frontend/src/app/profile/page.tsx`、`frontend/src/components/ProfileView.tsx`、`frontend/src/components/ProfileView.test.tsx`、`frontend/src/components/ProfileProvider.tsx`、`frontend/src/lib/profile.ts`、`frontend/src/lib/profile.test.ts`
- **変更したファイル**:
  - `backend/app/main.py`、`backend/app/models.py`、`backend/app/schemas.py`
  - `frontend/src/app/layout.tsx`、`frontend/src/app/globals.css`、`frontend/src/components/AppShell.tsx`、`frontend/src/components/AppShell.test.tsx`、`frontend/src/components/AppMark.test.tsx`、`frontend/src/lib/api.ts`
  - `README.md`、`docs/requirements.md`、`docs/design.md`、`docs/verification-log.md`、`docs/What_I_did.md`
- **なぜ**:
  issue #76。自分の名前を決められるようにし、これまでにどれだけ復習したかを見て、続ける励みにするため。
- **どう確かめたか**:
  `docker compose exec backend pytest`（`408 passed, 1 warning`。`test_profile.py` に 20 件、レビューの提案で `test_auth.py` のログインが要る API の一覧に `GET` / `PUT /api/profile` の 2 件を追加。0 件でも 8 週ぶんを返すこと、覚えた・まだ・まだ答えていないの数、他人の単語を数えないこと、通行証なし・改ざんは 401、名前の保存と読み直し、20 文字は通り 21 文字・空・空白だけ・改行入り・知らない項目は 400、他人の名前を変えないこと、ログインしても表示名を上書きしないこと、日曜の深夜と月曜の 0 時台が日本時間で別の週になること、8 週より前の単語も合計に入ること）が通ることを確認した。文字数の確かめと、本人の分だけに絞る条件をそれぞれわざと外すと、テストが失敗することも確かめた。フロントエンドは `npx tsc --noEmit`、`npx vitest run`（`63 passed`。15 件追加）、CI と同じダミーの値での `next build` が通った。手元の画面で、単語が 0 件でも数とグラフが崩れないこと、21 文字の名前で「名前は 20 文字以内にしてください。」と「21 / 20」が出て送られないことを確かめた（手元のアカウントの名前は保存していない）。詳細は [`docs/verification-log.md`](./verification-log.md) の「プロフィール画面（issue #76）」を参照。
- **つまずいたこと**:
  幅の狭い画面で、4 つの数のカードが 3 枚と 1 枚に分かれ、1 枚だけ浮いて見えた。横 1 列か 2 枚ずつ 2 段にし、切り替えは画面の幅ではなく中身の幅で決めるようにした（メニューの開け閉めで中身の幅が変わるため）。また、オーナーに「まだ」の色が数（茶色）と帯（黄色）で違うと指摘され、両方を同じ橙にそろえた。そのあと、重く見えるとのことで、緑と橙を明るめ（#3f9e00、#f59a00）にした。この明るさでは、色の見え方によって緑と橙が近く見え、橙の数字は白地との差も小さくなる。帯の切れ目と、数を書いた凡例でも見分けられるので、オーナーの好みを優先した。復習した単語が 0 のときに出していた「復習で『覚えた』『まだ』と答えると、ここに数が出ます。」と「復習へ」のリンクも、いらないとのことで外した。

## プロフィール画面のグラフの下の説明文を外す（PR #79）

- **日付**: 2026-12-08
- **issue**: [#76](https://github.com/kumashii/PBL-individual/issues/76)
- **プルリクエスト**: [#79](https://github.com/kumashii/PBL-individual/pull/79)（マージ済み、2026-12-08）
- **何をしたか**:
  プロフィール画面の一番下にあった説明文（「棒や点にマウスを乗せると、その週の数が出ます。週は月曜日から数えます。単語帳から消した単語は数えません。」）と、その CSS を外した。マウスを乗せると数が出る動きと、読み上げ用の見えない表はそのまま。設計書の 5.1 を直した。このファイルでは、PR #78 の節をマージ済みに直した。
- **変更したファイル**:
  - `frontend/src/components/ProfileView.tsx`、`frontend/src/app/globals.css`
  - `docs/design.md`、`docs/What_I_did.md`
- **なぜ**:
  オーナーが、いらないと判断したため。この変更は PR #78 がマージされたあとに push したので、#78 には入らず、別の PR にした。
- **どう確かめたか**:
  `cd frontend && npx tsc --noEmit` と `npx vitest run`（`63 passed`）が通ることを確認した。
- **つまずいたこと**:
  なし。

## プロフィールのアイコンを、動物と小物から選べるようにする（PR #81）

- **日付**: 2026-12-08
- **issue**: [#80](https://github.com/kumashii/PBL-individual/issues/80)
- **プルリクエスト**: [#81](https://github.com/kumashii/PBL-individual/pull/81)（マージ済み、2026-12-08）
- **何をしたか**:
  プロフィールのアイコン（名前の横の丸）を、アプリが用意した動物 12 種から選べるようにし、小物（リボン・メガネ・ヘッドホン・ベレー帽・マフラー・王冠）を 1 つ重ねられるようにした。絵は SVG でアプリに同梱し（`components/Avatar`）、`users` には選んだ動物と小物の名前だけを置く（マイグレーション 0009 で `avatar_animal`・`avatar_accessory` を追加）。`PUT /api/profile/avatar` で保存し、`GET /api/profile` は、今のアイコンと、小物ごとに使えるかと条件を返す。リボン以外の小物は、ごほうびとして、単語帳の単語数（メガネ 30 語）や覚えた数（ヘッドホン 50 語〜王冠 500 語）が条件に届くと使えるようになる。条件は今の数で判定し、新しい記録は増やしていないので、覚えた数が条件を下回ると小物は外れて見える。用意していない名前と、まだ使えない小物は保存しない。画面では、プロフィールの「アイコンを変える」で小さな窓を開き、上の見本で組み合わせを見ながら、「動物」「小物」のタブで選んで「これにする」で保存する。まだ使えない小物は薄くし、鍵と条件を出して押せないようにした。左のメニューの丸も同じアイコンにした。見せ方（窓で開く、タブ、小物の種類）と条件の数は、オーナーがモックで決めた。要件定義書（0.14）・設計書（0.34）・README を更新した。このファイルでは、PR #79 の節をマージ済みに直した。
- **追加したファイル**:
  - `backend/alembic/versions/0009_avatar_add_avatar_columns.py`
  - `frontend/src/components/Avatar.tsx`、`frontend/src/components/Avatar.test.tsx`、`frontend/src/components/AvatarDialog.tsx`、`frontend/src/lib/avatar.ts`
- **変更したファイル**:
  - `backend/app/api/profile.py`、`backend/app/services/profile.py`、`backend/app/models.py`、`backend/app/schemas.py`、`backend/tests/test_profile.py`、`backend/tests/test_auth.py`
  - `frontend/src/app/globals.css`、`frontend/src/components/AppShell.tsx`、`frontend/src/components/AppShell.test.tsx`、`frontend/src/components/AppMark.test.tsx`、`frontend/src/components/ProfileProvider.tsx`、`frontend/src/components/ProfileView.tsx`、`frontend/src/components/ProfileView.test.tsx`、`frontend/src/lib/api.ts`
  - `README.md`、`docs/requirements.md`、`docs/design.md`、`docs/verification-log.md`、`docs/What_I_did.md`
- **なぜ**:
  issue #80。アイコンを自分らしくできるようにするため。写真のアップロードは画像の置き場所が要り、登録や料金がかかりうるので、同梱の絵から選ぶ形にした。小物とごほうびは、オーナーの希望で同じ PR に入れた。
- **どう確かめたか**:
  `docker compose exec backend pytest`（`422 passed, 1 warning`。`test_profile.py` に 13 件、`test_auth.py` に 1 件追加。未設定のときの形と小物の条件、動物と小物の保存と読み直し、頭文字に戻せること、用意していない動物・小物とまだ使えない小物と知らない項目と小物を省いた送り方は 400、単語帳が 30 語に届くとメガネ・覚えた数が 50 に届くとヘッドホンが使えること、覚えた数が減ると小物が外れて見えること、他人のアイコンを変えないこと、通行証なしは 401）が通ることを確認した。小物の条件の確かめと、動物の名前の確かめをそれぞれわざと外すと、テストが失敗することも確かめた。フロントエンドは `npx tsc --noEmit`、`npx vitest run`（`74 passed`。11 件追加。窓の中で Tab が回ることと、Esc で閉じることを含む）が通った。手元の画面で、窓を開き、ネコとリボンを選んで保存すると、プロフィールとメニューの丸が変わり、再読み込みしても残ることを確かめた。まだ使えない小物は薄く、鍵と条件が出た。確かめたあと、手元のアカウントのアイコンは未設定に戻した。詳細は [`docs/verification-log.md`](./verification-log.md) の「プロフィールのアイコン（issue #80）」を参照。
- **つまずいたこと**:
  名前が無い人には、動物を選ばないときに頭文字ではなく人の形が出るのに、選ぶ窓では「頭文字」と書いていた。名前が無いときは「なし」と書くようにした。レビューで、メガネの境目のテストが無いこと、API に小物を送らないと保存済みの小物が消えること、窓を開いているときに Tab でフォーカスが窓の外へ出ることを指摘された。境目のテストを足し、動物と小物を必ず送らせ（省くと 400）、Tab を窓の中で回すようにした。手元でのビルドは、開発中の画面のサーバーと同じフォルダを使うので行わず、CI のビルドで確かめることにした。

## デプロイの間に、プロフィール画面が開けなくなる不具合を直す（PR #82）

- **日付**: 2026-12-08
- **issue**: [#80](https://github.com/kumashii/PBL-individual/issues/80)
- **プルリクエスト**: [#82](https://github.com/kumashii/PBL-individual/pull/82)（マージ済み、2026-12-08）
- **何をしたか**:
  PR #81 を `dev` に入れた直後、stg でプロフィールを開くと「This page couldn't load」になった。画面（Vercel）は 1 分ほどで新しくなるのに、API（Render）は作り直しとマイグレーションに数分かかる。その間の古い API は `avatar` と `accessories` を返さず、新しい画面がそれを読もうとして止まっていた。メニューの丸も同じ値を使うので、画面全体が出なくなっていた。`lib/api` でプロフィールの答えをそろえ、無い値は「未設定」（動物も小物もなし、小物の一覧は空）として埋めるようにした。このファイルでは、PR #75 と PR #81 の節をマージ済みに直した。
- **追加したファイル**:
  - `frontend/src/lib/api.test.ts`
- **変更したファイル**:
  - `frontend/src/lib/api.ts`
  - `docs/design.md`、`docs/verification-log.md`、`docs/What_I_did.md`
- **なぜ**:
  stg と同じく本番も、画面の方が先に新しくなる。リリースのたびに数分、画面全体が止まるのを防ぐため。
- **どう確かめたか**:
  `cd frontend && npx tsc --noEmit` と `npx vitest run`（`76 passed`。`api.test.ts` に 2 件追加。アイコンを返さない古い API の答えでも未設定として埋めること、返す API ならそのまま使うこと）が通ることを確認した。
- **つまずいたこと**:
  PR #81 では、画面と API が同じときに新しくなる前提で書いていた。新しい値を読む画面は、古い API と話す時間があることを考えて作る必要があった。

## 3 回目のリリースのあと、本番での確認を記録する

- **日付**: 2026-12-09
- **issue**: [#80](https://github.com/kumashii/PBL-individual/issues/80)（[#76](https://github.com/kumashii/PBL-individual/issues/76) も同じリリース）
- **プルリクエスト**: [#84](https://github.com/kumashii/PBL-individual/pull/84)
- **何をしたか**:
  リリース PR #83（`dev` → `main`）のマージのあと、本番の画面と API が新しくなったこと、マイグレーション 0008・0009 が当たったこと、プロフィールとアイコンが本番で使えることを確かめ、`docs/verification-log.md` に書いた。このファイルでは、PR #82 の節をマージ済みに直した。
- **追加したファイル**: なし
- **変更したファイル**:
  - `docs/verification-log.md`、`docs/What_I_did.md`
- **なぜ**:
  リリース PR の「マージ後の確認」を記録に残すため。
- **どう確かめたか**:
  本番の Vercel のデプロイの状態を GitHub で見た。本番の API の `/api/health` と、ログインせずに `/api/profile` を呼んだ結果（401。存在しない住所は 404）を見た。ログインが要る確認（`/profile` が開く、表示名とアイコンの保存）は、オーナーが本番で行った。コードは変えていないので、自動テストは走らせていない。
- **つまずいたこと**:
  なし。
