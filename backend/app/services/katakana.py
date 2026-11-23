"""字幕の英文に、ネイティブの話し方に近いカタカナの読みを付ける（FR-010、issue #49）。

- 読みは AI（Groq）に作らせる。単語ごとの辞書の読みではなく、つながりや弱く読む部分を反映させるため（オーナーの判断）
- 20 行まとめて 1 回で頼む。無料枠は回数（1 日 1,000）よりトークン（1 日 20 万）が先に尽きるので、
  指示文を何度も送らずに済むようまとめる（オーナーと決めた）
- 一度作った読みは保存し、次からは AI を呼ばない（cue_katakana）。答えが字幕と合わなかった行も failed として残し、
  同じ行を何度も頼まない
- AI の答えのまとまり（chunk）は、字幕の本文の中の位置（start / end）に直して保存する。画面は本文を位置で切り分けて
  読みを振るので、AI が本文を書き換えても画面の単語（押すと意味が出る）は崩れない
- commit はしない（入口が確定する）
"""

import logging
import re
import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import CueKatakana, SubtitleCue
from app.services import ai_usage, groq_client
from app.services import sources as sources_service

logger = logging.getLogger("katakana")

# 1 回で頼む行数の上限。オーナーと決めた（2026-11-23）。7 行で約 1,900 トークンだったので、20 行で 1 分の上限（8,000）に収まる。
MAX_BATCH = 20

# 2026-11-23 に実際の字幕で試し、例と決まりを足すと「メイカ」「フェイウド」「ラニン」のようにつながりが出るようになった。
# 20 行で試すと、後ろの行ほど辞書の読みに戻り、例の "don't know" につられて "Don't be" を「ドンノウ」とする誤りも出たので、
# その例を外し、よく出る組み合わせと「全部の行に当てはめる」を足した（20 行とも本文に合い、約 2,100 トークン）。
# 考える量を medium にすると、JSON の形を崩して返すことがあったので low のままにする。
SYSTEM_PROMPT = """You write Japanese katakana readings of English subtitle lines, showing how a native speaker ACTUALLY pronounces them in casual, connected speech. This is for Japanese learners, so do NOT write dictionary-style word-by-word katakana.

Apply these connected-speech rules:
- Linking: a final consonant joins the next vowel. "make a" -> メイカ, "an apple" -> アナポー, "when it" -> ウェニッ
- Flap t/d between vowels: "get up" -> ゲラッ, "a lot of" -> アララ, "water" -> ワラー
- Reductions: "and" -> アン/ン, "to" -> タ/ドゥ, "you" -> ヤ/ユ, "going to" -> ガナ, "want to" -> ワナ, "let me" -> レミ, "give me" -> ギミ
- Final stops are barely released: "kept" -> ケプ, "stopped" -> スタップ, "good" -> グッ
- -ed endings: /t/ after voiceless, /d/ after voiced, /id/ only after t or d: "failed" -> フェイウド, "worked" -> ワークト, "wanted" -> ワニッド
- Dark L at the end of a syllable sounds like ウ: "small" -> スモーウ, "feel" -> フィーウ
- -ing is often ン: "running" -> ラニン, "going" -> ゴウイン
- Th is ザ/ズ or サ/ス: "that's" -> ザッツ, "think" -> スィンク

Apply the rules to EVERY line, including the last ones. Common pairs: "get out" -> ゲラウ, "put it" -> プリッ, "a lot of" -> アララ, "did you" -> ディジュ, "what are you" -> ワラユ.

Split each line into short chunks that are said in one breath, usually 1 to 4 words. Copy each chunk's text EXACTLY from the line, in order, without changing letters, case or punctuation. Inside a chunk, write the katakana as it is heard. Use only katakana, the long mark ー and spaces in the reading; no punctuation, letters or parentheses.

Example:
0: I want to get up and make a lot of friends.
{"lines":[{"i":0,"chunks":[{"t":"I want to","k":"アイ ワナ"},{"t":"get up","k":"ゲラップ"},{"t":"and make a lot of","k":"ン メイカ ララ"},{"t":"friends.","k":"フレンズ"}]}]}

Return only JSON in exactly that shape, one entry per input line."""

# 読みに残す文字: カタカナ（小さい字を含む）、長音、中黒、空白。AI がときどき付ける「.」「(ト)」などは外す。
_PARENTHESIZED = re.compile(r"[(（][^)）]*[)）]")
_NOT_KANA = re.compile(r"[^ァ-ヺー・　 ]")
_SPACES = re.compile(r"[\s　]+")
# 字幕の ’ と AI の ' のように、同じ形に見える文字を同じとみなして探す。長さは変えない。
# 字幕の中の改行は、AI には空白にして送るので、探すときも空白とみなす。
_LOOSE = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "\n": " ", "\r": " ", "\t": " "})


class SourceNotFound(Exception):
    """ソースが無い、または他人の分。"""


class InvalidKatakanaRequest(Exception):
    """頼み方が正しくない。message は利用者向けの日本語。"""


@dataclass(frozen=True)
class Chunk:
    start: int
    end: int
    kana: str


@dataclass(frozen=True)
class LineReading:
    cue_id: uuid.UUID
    status: str
    chunks: list[Chunk]


def list_readings(session: Session, user_id: uuid.UUID, source_id: uuid.UUID) -> list[LineReading]:
    """保存してある読みを返す。AI は呼ばない。"""
    source = sources_service.find_source(session, user_id, source_id)
    if source is None:
        raise SourceNotFound()
    rows = session.scalars(
        select(CueKatakana)
        .join(SubtitleCue, SubtitleCue.id == CueKatakana.cue_id)
        .where(SubtitleCue.source_id == source.id)
        .order_by(SubtitleCue.cue_index)
    ).all()
    return [_to_reading(row) for row in rows]


def generate_readings(
    session: Session,
    user_id: uuid.UUID,
    source_id: uuid.UUID,
    cue_ids: list[uuid.UUID],
) -> list[LineReading]:
    """指定した行の読みを返す。まだ無い行だけを、1 回で AI に頼んで作る。

    AI を呼ぶ前に、今日の回数を数える（上限なら ai_usage.QuotaExceeded）。AI の失敗は
    groq_client.AiUnavailable / AiRateLimited のまま伝える。失敗したときは入口が確定しないので、回数も戻る。
    """
    source = sources_service.find_source(session, user_id, source_id)
    if source is None:
        raise SourceNotFound()
    unique_ids = list(dict.fromkeys(cue_ids))
    if not unique_ids:
        raise InvalidKatakanaRequest("読みを作る字幕の行を指定してください。")
    if len(unique_ids) > MAX_BATCH:
        raise InvalidKatakanaRequest(f"一度に頼めるのは {MAX_BATCH} 行までです。")

    cues = session.scalars(
        select(SubtitleCue)
        .where(SubtitleCue.source_id == source.id, SubtitleCue.id.in_(unique_ids))
        .order_by(SubtitleCue.cue_index)
    ).all()
    if len(cues) != len(unique_ids):
        # 他人のソースの行や、無い行が混ざっている。どれかは伝えない（あるかどうかを漏らさないため）。
        raise InvalidKatakanaRequest("指定した字幕の行が見つかりません。")

    saved = {
        row.cue_id: row
        for row in session.scalars(select(CueKatakana).where(CueKatakana.cue_id.in_(unique_ids))).all()
    }
    missing = [cue for cue in cues if cue.id not in saved]
    if missing:
        if not groq_client.is_configured():
            raise groq_client.AiUnavailable("GROQ_API_KEY is not set")
        ai_usage.reserve(session)
        result = groq_client.chat_json(SYSTEM_PROMPT, _user_prompt(missing))
        ai_usage.add_tokens(session, result.total_tokens)
        answers = _answers_by_index(result.content)
        model = get_settings().groq_model
        failed = 0
        for index, cue in enumerate(missing):
            chunks = align_chunks(cue.text, answers.get(index))
            status = "ok" if chunks else "failed"
            failed += status == "failed"
            row = {
                "cue_id": cue.id,
                "status": status,
                "chunks": [{"start": c.start, "end": c.end, "kana": c.kana} for c in chunks],
                "model": model,
            }
            # ほぼ同時に同じ行を頼まれても、先に保存した方を残す。
            session.execute(insert(CueKatakana).values(**row).on_conflict_do_nothing(index_elements=["cue_id"]))
        session.flush()
        logger.info(
            "katakana generated: source_id=%s lines=%d failed=%d tokens=%d",
            source.id,
            len(missing),
            failed,
            result.total_tokens,
        )
        saved = {
            row.cue_id: row
            for row in session.scalars(select(CueKatakana).where(CueKatakana.cue_id.in_(unique_ids))).all()
        }
    return [_to_reading(saved[cue.id]) for cue in cues if cue.id in saved]


def align_chunks(text: str, answer: object) -> list[Chunk]:
    """AI の答えのまとまりを、字幕の本文の中の位置に直す。順番どおりに見つからなければ空（failed）。"""
    if not isinstance(answer, list):
        return []
    haystack = text.translate(_LOOSE)
    lowered = haystack.lower()
    cursor = 0
    chunks: list[Chunk] = []
    for item in answer:
        if not isinstance(item, dict):
            return []
        piece = item.get("t")
        kana = clean_kana(item.get("k"))
        if not isinstance(piece, str) or not piece.strip():
            return []
        needle = piece.strip().translate(_LOOSE)
        start = _find_on_word_boundary(haystack, needle, cursor)
        if start < 0:
            # 大文字・小文字だけ違うときは、同じとみなす（文頭の大文字を AI が小文字にすることがある）。
            start = _find_on_word_boundary(lowered, needle.lower(), cursor)
        if start < 0:
            return []
        end = start + len(needle)
        cursor = end
        if kana:
            chunks.append(Chunk(start=start, end=end, kana=kana))
    return chunks


def _find_on_word_boundary(haystack: str, needle: str, cursor: int) -> int:
    """needle を、前後が単語の途中でない位置で探す。無ければ -1。

    AI が failed を fail と書き換えると、fail は本文の一部として見つかってしまい、画面で単語の途中に読みの区切りが入る。
    区切りは単語の切れ目にしか置かない。
    """
    start = haystack.find(needle, cursor)
    while start >= 0:
        end = start + len(needle)
        before_ok = start == 0 or not _is_word_char(haystack[start - 1]) or not _is_word_char(needle[0])
        after_ok = end == len(haystack) or not _is_word_char(haystack[end]) or not _is_word_char(needle[-1])
        if before_ok and after_ok:
            return start
        start = haystack.find(needle, start + 1)
    return -1


def _is_word_char(char: str) -> bool:
    return char.isalnum() or char == "'"


def clean_kana(value: object) -> str:
    if not isinstance(value, str):
        return ""
    text = _PARENTHESIZED.sub("", value)
    text = _NOT_KANA.sub("", text)
    return _SPACES.sub(" ", text).strip()


def _user_prompt(cues: list[SubtitleCue]) -> str:
    # 行の中の改行は 1 行にまとめる。番号と本文の区切りがわからなくなるため。
    return "\n".join(f"{index}: {' '.join(cue.text.split())}" for index, cue in enumerate(cues))


def _answers_by_index(content: object) -> dict[int, object]:
    """AI の答えから、行の番号 → まとまりの一覧を作る。{"lines": [...]} でも、配列だけでも読む（試しで両方あった）。"""
    lines = content.get("lines") if isinstance(content, dict) else content
    if not isinstance(lines, list):
        return {}
    answers: dict[int, object] = {}
    for position, line in enumerate(lines):
        if not isinstance(line, dict):
            continue
        index = line.get("i", position)
        if isinstance(index, int) and index not in answers:
            answers[index] = line.get("chunks")
    return answers


def _to_reading(row: CueKatakana) -> LineReading:
    chunks = [
        Chunk(start=int(c["start"]), end=int(c["end"]), kana=str(c["kana"]))
        for c in (row.chunks or [])
        if isinstance(c, dict)
    ]
    return LineReading(cue_id=row.cue_id, status=row.status, chunks=chunks)
