# 同梱データ

## ejdict.tsv.gz（英和辞書 EJDict）

単語ポップアップの日本語の意味に使う英和辞書（issue #34）。`app/services/ejdict.py` が読む。

- 取得元: [kujirahand/EJDict](https://github.com/kujirahand/EJDict)（コミット `2dd9e71ffcefce89b4d946ce07bf51fa0573aac0`、2026-11-22 に取得）
- ライセンス: パブリックドメイン（[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/deed.ja)）。全文は同じフォルダの `EJDICT_LICENSE`
- 形式: 取得元の `src/a.txt` 〜 `src/z.txt` をこの順につなげ、gzip で圧縮したもの。1 行が「見出し（綴り違いはカンマ区切り）\t 意味」。中身は手を加えていない
- 大きさ: 45,366 行、圧縮前 約 4.6MB、圧縮後 約 1.8MB

作り直すとき（取得元の版を上げるとき）は、コミットを決めて次のようにし、このファイルのコミットと行数を直す。

```bash
COMMIT=2dd9e71ffcefce89b4d946ce07bf51fa0573aac0
curl -sL -o ejdict.tar.gz "https://codeload.github.com/kujirahand/EJDict/tar.gz/$COMMIT"
tar xzf ejdict.tar.gz
cat EJDict-$COMMIT/src/*.txt | gzip -9 -n > backend/app/data/ejdict.tsv.gz
cp EJDict-$COMMIT/LICENSE backend/app/data/EJDICT_LICENSE
```
