## 概要

`dev` の内容を `main`（本番）に入れます。

<!-- 前のリリースから何が増えたかを 1〜2 行で書く。 -->

## 含まれる変更

<!-- 前のリリースのあとに dev に入った PR を並べる。
     例: gh pr list --base dev --state merged --search "merged:>YYYY-MM-DD" -->

- #
- #

## DB マイグレーション

<!-- 「なし」か「あり」。ありなら、増えたファイル（backend/alembic/versions）と、stg で先に流して問題なかったことを書く。
     本番の Render は、起動のたびに alembic upgrade head を流す。 -->

なし

## 環境変数の変更

<!-- 「なし」か、本番の Vercel・Render に足す／変える変数の名前。値は書かない。
     ありなら、マージの前に本番に設定しておく。 -->

なし

## マージ前の確認

- [ ] `dev` の最新コミットで CI が成功している（backend pytest、frontend tsc / test / build）
- [ ] stg（https://pbl-individual-stg.vercel.app）で、ログイン、字幕の取り込み、学習、単語帳、復習をひととおり確かめた
- [ ] 環境変数の変更があれば、本番に設定した
- [ ] オーナーがマージを承認する

## マージ後の確認

- [ ] 本番の Render（`pbl-individual-api-prod`）と Vercel（`pbl-individual-prod`）で、この PR のマージのコミットが自動でデプロイされた
- [ ] 本番（https://pbl-individual-prod.vercel.app）で、ログインと主な流れが動く
- [ ] この PR で入った変更を、本番で確かめた

## 注意

- 秘密の値は含めない。
