# 作業を始める前に

このリポジトリは、英語字幕で学ぶ学習アプリの PBL です。フロントエンドは Next.js（TypeScript）、バックエンドは FastAPI、データベースは PostgreSQL、起動は Docker Compose です。

このファイルは入り口です。詳しいルールはここに繰り返さず、[docs/workflow-rules.md](docs/workflow-rules.md) を正とします。

## 最初に読む順番

1. [docs/workflow-rules.md](docs/workflow-rules.md)（進め方のルール）
2. [docs/requirements.md](docs/requirements.md)（要件定義書）
3. [docs/design.md](docs/design.md)（設計書）
4. [docs/What_I_did.md](docs/What_I_did.md)（各プルリクエストで追記するひな形）
5. [docs/verification-log.md](docs/verification-log.md)（確認結果の記録）

## 役割

役割はボットの名前ではなく、仕事の内容で考える。指示された役割で動く。指定がなければ「実装する人」として動く。

| 役割 | すること |
|------|----------|
| 実装する人 | issue 単位で実装し、`dev` 向けのプルリクエストを開く。レビュー指摘を直す |
| レビューする人 | ユーザーに指示されたときだけ、プルリクエストをレビューする。マージの最終承認はしない |
| 計画・issue 管理する人 | 要件・設計の更新、作業の分解、issue の作成と優先順位の整理 |
| オーナー | マージ、issue やプルリクエストのクローズ、方針の決定。リポジトリの所有者だけが行う |

## 必ず守ること

- 最新の `dev` から `feature/*`、`fix/*`、`docs/*` ブランチを切り、プルリクエストは `dev` 向けに出す
- 1つのプルリクエストは、原則として 1つの issue に対応させる
- テストは `docs/workflow-rules.md` の「テストの方針」に従う。#3 以降、バックエンドの API を追加・変更するときは、正常な場合とエラーの場合のテストをそれぞれ最低1つ書く。自動テストがある場合は、プルリクエスト前に `docker compose exec backend pytest` をすべて通し、結果を PR の説明と `docs/What_I_did.md` に書く
- コードの分け方、マイグレーション、コメントは `docs/workflow-rules.md` の「コードの書き方」に従う
- 一度 `dev` に入れたマイグレーションファイルは書き換えない
- 同じプルリクエストの中で `docs/What_I_did.md` に1節を追記する
- 実装や起動手順が変わったら、同じ作業の中でドキュメントも更新する
- コミットメッセージの形式は `docs/workflow-rules.md` の「コミットメッセージルール」に従う
- マージしない。issue やプルリクエストを閉じたり、開き直したりしない。レビューを依頼しない
- `.env` などの秘密情報をコミットしない。会話やコードに秘密情報を貼らない
- 認証は `docs/workflow-rules.md` の「認証」に従う。パスワードはアプリで保存しない（Neon Auth に任せる）。ヘルスチェック以外の API は `current_user` で通行証を確かめ、未ログインは 401、他人のデータは 404 にする
- 開発用のログイン省略は置かない。Neon Auth の設定値と `NEON_AUTH_COOKIE_SECRET` はリポジトリや会話に書かない
- オーナーの了解なく、有料のサービスを使ったり、新規登録したりしない
- インターン先など、他社固有の情報はコピーしない

## 迷ったとき

要件が曖昧なとき、ルールが食い違うとき、料金がかかりそうなとき、取り消せない操作をする前は、推測せずに止めてオーナーに聞く。

## よく使うコマンド

```bash
cp .env.example .env
docker compose up --build
docker compose exec backend pytest
docker compose exec backend alembic upgrade head
```
