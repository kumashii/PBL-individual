"""単語の整形と、辞書を引く処理。

日本語の意味は同梱の英和辞書（app.services.ejdict）から、発音記号と英語の語釈は外部の辞書 API
（Free Dictionary API）から取り、1 つの DictionaryEntry にまとめる（issue #34）。

辞書 API の応答の形は、このモジュールの中で内部の形（DictionaryEntry）にそろえる。
辞書のサービスを替えるときは、このモジュールだけを直し、API の入出力は変えない（docs/design.md 4.1）。
"""

import logging
import re
import urllib.parse
from dataclasses import dataclass, field

import requests

from app.config import get_settings
from app.services import ejdict, inflection

logger = logging.getLogger("dictionary")

DEFAULT_BASE_URL = "https://api.dictionaryapi.dev/api/v2/entries/en"
# 設計書 9.1 の目安（5秒）。辞書は学習の途中で引くので、長く待たせない。
REQUEST_TIMEOUT_SECONDS = 5
WORD_MAX_LENGTH = 64
# ポップアップで読み切れる量にする。辞書によっては 1 つの品詞に 20 以上の語釈がある。
MAX_DEFINITIONS_PER_PART = 3

# 英字だけ、または I'm や don't のように間にアポストロフィを 1 つずつ挟んだ形だけを辞書で引く。
_WORD = re.compile(r"^[a-z]+(?:'[a-z]+)*$")
# 字幕にはタイポグラフィの引用符（’ など）が混ざる。辞書は半角の ' で登録されているため置き換える。
_APOSTROPHES = str.maketrans({"’": "'", "‘": "'", "ʼ": "'"})
# 単語の前後に付いた句読点や引用符を外す。間のアポストロフィは残す。
_EDGE_PUNCTUATION = re.compile(r"^[^a-z]+|[^a-z]+$")


class InvalidWord(Exception):
    """辞書で引ける形の単語ではないとき。message は利用者向けの日本語。"""


class WordNotFound(Exception):
    """英和辞書にも英英辞書にも載っていないとき。"""


class DictionaryUnavailable(Exception):
    """辞書 API に接続できない、または想定しない応答が返ったとき。"""


@dataclass(frozen=True)
class Meaning:
    part_of_speech: str | None
    definitions: list[str]


@dataclass(frozen=True)
class DictionaryEntry:
    word: str
    pronunciation: str | None
    # 英英辞書の語釈。英和辞書に載っていない語のときに画面に出す。
    meanings: list[Meaning]
    # 英和辞書の日本語の意味。画面ではこちらを先に（あれば、こちらだけを）出す。
    japanese_meanings: list[str] = field(default_factory=list)
    # 変化形を元の形で引いたとき（failed → fail）の、元の形と変化の名前（issue #43）。そのままの形で引けたら None。
    base_form: str | None = None
    inflection: str | None = None


def normalize_word(raw: str) -> str:
    """クリックされた語を、辞書で引く形（小文字、前後の記号なし）にする。"""
    stripped = raw.strip()
    if not stripped:
        raise InvalidWord("調べる単語を指定してください。")
    word = _EDGE_PUNCTUATION.sub("", stripped.translate(_APOSTROPHES).lower())
    if not word:
        raise InvalidWord("英語の単語（英字）だけを調べられます。")
    if len(word) > WORD_MAX_LENGTH:
        raise InvalidWord(f"単語は{WORD_MAX_LENGTH}文字以内にしてください。")
    if not _WORD.fullmatch(word):
        raise InvalidWord("英語の単語（英字）だけを調べられます。")
    return word


def lookup(word: str) -> DictionaryEntry:
    """整形済みの単語を英和辞書と英英辞書で引き、1 つにまとめて返す。

    - 日本語の意味は英和辞書から、発音記号と英語の語釈は英英辞書（外部 API）から取る
    - どちらか一方に載っていれば返す。英和辞書に載っていれば、英英辞書につながらなくても
      発音記号なしで返す（日本語の意味のほうが学習には大事なため）
    - world's や it's のように 's が付いた語は、辞書にないことが多い。どちらにも無ければ 's を外して引き直す
    - 英和辞書にそのままの形で無い変化形（failed、friends）は、元の形（fail、friend）の日本語の意味を出す。
      発音記号と英語の語釈は、押した語のまま英英辞書で引く（fail の発音は failed の発音ではないため）
    - 返す DictionaryEntry の word は、実際に引けた語にする（画面で何を調べた結果かがわかるようにするため）
    """
    candidates = [word]
    if word.endswith("'s") and len(word) > 2:
        candidates.append(word[:-2])

    # 英英辞書につながらなかったときの例外。's を外した語も英和辞書で引いてから、エラーにするかを決める。
    # world's は英和辞書に無いが world はある。英英辞書が落ちていても、日本語の意味は出せるようにするため。
    unavailable: DictionaryUnavailable | None = None
    for candidate in candidates:
        japanese = ejdict.japanese_meanings(candidate)
        inflected = None if japanese else inflection.lookup_base_form(candidate)
        if inflected is not None:
            japanese = inflected.meanings
        english: DictionaryEntry | None = None
        # 一度つながらなかったら、もう呼ばない。タイムアウトを 2 回待たせないため。
        if unavailable is None:
            try:
                english = _lookup_once(candidate)
            except WordNotFound:
                pass
            except DictionaryUnavailable as exc:
                unavailable = exc
        if japanese or english is not None:
            return DictionaryEntry(
                word=candidate,
                pronunciation=english.pronunciation if english else None,
                meanings=english.meanings if english else [],
                japanese_meanings=japanese,
                base_form=inflected.base_form if inflected else None,
                inflection=inflected.inflection if inflected else None,
            )
    if unavailable is not None:
        raise unavailable
    raise WordNotFound()


def _lookup_once(word: str) -> DictionaryEntry:
    url = f"{_base_url()}/{urllib.parse.quote(word, safe='')}"
    try:
        response = requests.get(url, timeout=REQUEST_TIMEOUT_SECONDS)
    except requests.RequestException as exc:
        logger.warning("dictionary request failed: word=%s error=%s", word, type(exc).__name__)
        raise DictionaryUnavailable() from exc

    if response.status_code == 404:
        # 設計書 8.1: 辞書の 404 は回復できる異常として WARNING にする。
        logger.warning("word not found: word=%s", word)
        raise WordNotFound()
    if response.status_code != 200:
        logger.warning("dictionary returned status: word=%s status=%s", word, response.status_code)
        raise DictionaryUnavailable()

    try:
        payload = response.json()
    except ValueError as exc:
        logger.warning("dictionary returned invalid json: word=%s", word)
        raise DictionaryUnavailable() from exc

    entry = parse_entries(word, payload)
    if not entry.meanings:
        # 200 でも語釈が空のことがある。利用者から見れば「見つからない」と同じなので、そちらに寄せる。
        raise WordNotFound()
    return entry


def parse_entries(word: str, payload: object) -> DictionaryEntry:
    """Free Dictionary API の応答（見出しの配列）を 1 つの DictionaryEntry にまとめる。

    同じ単語でも語源ごとに見出しが分かれて返ることがある。品詞が同じものは 1 つにまとめ、
    最初に出てきた順に並べる。
    """
    if not isinstance(payload, list):
        raise DictionaryUnavailable()

    pronunciation: str | None = None
    by_part: dict[str | None, list[str]] = {}
    for entry in payload:
        if not isinstance(entry, dict):
            continue
        if pronunciation is None:
            pronunciation = _pronunciation_of(entry)
        for meaning in entry.get("meanings") or []:
            if not isinstance(meaning, dict):
                continue
            part = meaning.get("partOfSpeech") or None
            collected = by_part.setdefault(part, [])
            for definition in meaning.get("definitions") or []:
                text = definition.get("definition") if isinstance(definition, dict) else None
                if isinstance(text, str) and text.strip() and len(collected) < MAX_DEFINITIONS_PER_PART:
                    collected.append(text.strip())

    meanings = [
        Meaning(part_of_speech=part, definitions=definitions)
        for part, definitions in by_part.items()
        if definitions
    ]
    return DictionaryEntry(word=word, pronunciation=pronunciation, meanings=meanings)


def _pronunciation_of(entry: dict) -> str | None:
    # 見出しの phonetic が無い単語でも、phonetics の中には発音記号が入っていることがある（hello など）。
    phonetic = entry.get("phonetic")
    if isinstance(phonetic, str) and phonetic.strip():
        return phonetic.strip()
    for item in entry.get("phonetics") or []:
        text = item.get("text") if isinstance(item, dict) else None
        if isinstance(text, str) and text.strip():
            return text.strip()
    return None


def _base_url() -> str:
    # Compose は未設定のとき空文字を渡すので、空なら既定の URL を使う。
    configured = get_settings().dictionary_api_base_url.strip()
    return (configured or DEFAULT_BASE_URL).rstrip("/")
