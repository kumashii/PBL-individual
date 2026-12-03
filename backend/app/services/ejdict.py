"""英和辞書 EJDict（パブリックドメイン CC0）から日本語の意味を引く（issue #34）。

データは app/data/ejdict.tsv.gz に同梱している（取得元と作り直し方は app/data/README.md）。
外部のサービスを使わないので、料金も登録もかからず、ネットワークが無くても引ける。
最初に引いたときに一度だけメモリへ読み込み、あとは同じ辞書を使う。
"""

import gzip
import logging
import re
from functools import lru_cache
from pathlib import Path

logger = logging.getLogger("ejdict")

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "ejdict.tsv.gz"
# ポップアップで読み切れる量にする。have などは意味の区切りが 10 を超える。
MAX_MEANINGS = 5

# EJDict は大事な訳語を『』で囲む。画面では囲みを外して出す。
_EMPHASIS = str.maketrans("", "", "『』")
# "=them" のように、別の見出しと同じ意味であることだけを書いた区切り。
_SAME_AS = re.compile(r"^=\s*(.+)$")


def japanese_meanings(word: str) -> list[str]:
    """整形済みの単語の日本語の意味を、区切り（" / "）ごとに返す。載っていなければ空のリスト。"""
    return all_meanings(word)[:MAX_MEANINGS]


def all_meanings(word: str) -> list[str]:
    """件数を絞らずに返す。変化形で引くときに、並べ替えてから絞るため（app.services.inflection）。"""
    meanings: list[str] = []
    for raw in _entries().get(word, []):
        for part in raw.split(" / "):
            text = _readable(part)
            if text and text not in meanings:
                meanings.append(text)
    return meanings


def _readable(part: str) -> str:
    text = part.translate(_EMPHASIS).strip()
    same_as = _SAME_AS.match(text)
    if same_as:
        return f"「{same_as.group(1).strip()}」と同じ"
    return text


@lru_cache(maxsize=1)
def _entries() -> dict[str, list[str]]:
    """見出し（小文字）→ 意味の文字列のリスト。

    "colour, color" のように綴り違いがカンマで並ぶ見出しは、それぞれの綴りで引けるようにする。
    "I" と "i" のように小文字にすると重なる見出しは、両方の意味を残す。
    """
    entries: dict[str, list[str]] = {}
    with gzip.open(DATA_PATH, mode="rt", encoding="utf-8") as data:
        for line in data:
            headwords, separator, meaning = line.rstrip("\n").partition("\t")
            if not separator or not meaning.strip():
                continue
            for headword in headwords.split(","):
                key = headword.strip().lower().replace("’", "'")
                if key:
                    entries.setdefault(key, []).append(meaning)
    logger.info("ejdict loaded: headwords=%d", len(entries))
    return entries
