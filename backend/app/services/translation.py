"""字幕の英文の一文ごとの日本語訳（FR-007、issue #52）。

- 訳は AI（Groq）に作らせる。カタカナ（app.services.katakana）とは別に頼む（オーナーの判断。まとめると、
  使わない方の分までトークンを使い、答えの形が崩れたときに両方作れなくなるため）
- カタカナと同じく、20 行まとめて 1 回で頼み、一度作った訳は保存して次からは AI を呼ばない（cue_translations）。
  答えにその行の訳が無かったときも failed として残し、同じ行を何度も頼まない
- 字幕の行は文の途中で切れていることがあるので、前後の行も「文脈」として渡す（訳はしない）
- 1 日の回数は、カタカナと共通の ai_usage で数える（FR-012）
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
from app.models import CueTranslation, SubtitleCue
from app.services import ai_usage, groq_client
from app.services import sources as sources_service

logger = logging.getLogger("translation")

# 1 回で頼む行数の上限。カタカナと同じ（オーナーと決めた、2026-11-23）。
MAX_BATCH = 20
# 頼む行の前後に、文脈として添える行数。
CONTEXT_LINES = 2
# 1 行の訳の長さの上限。AI が説明を足すなどして長くなったときに、画面が崩れないよう切る。
MAX_TEXT_LENGTH = 300

# 2026-11-23 に 20 行（前後の文脈つき）で試し、約 1,800 トークン、3 秒だった。2 行にまたがる文で、前の行に次の行の分まで
# 訳を入れてしまったので、「次の行の分は次の行に残す」を足した（足したあとは 20 行とも分かれた）。
SYSTEM_PROMPT = """You translate English subtitle lines into natural Japanese for Japanese learners of English.

- Translate each numbered line separately. Do not merge or split lines, and do not skip any.
- A line may be only part of a sentence. Use the other lines to understand the meaning, but translate only the words in that line. When a sentence continues on the next line, leave the rest for the next line, even if the Japanese sounds unfinished. Never repeat the meaning of another line.
- Write natural, spoken Japanese that fits the tone of the speaker (casual speech stays casual). Do not add explanations, notes, romaji or the English text.
- Keep names of people, places and products as they are usually written in Japanese.

Example input:
context before: I didn't think I could do it.
0: We failed too many times,
1: but we never gave up.
context after: And here we are.

Example output:
{"lines":[{"i":0,"ja":"何度も失敗したけど、"},{"i":1,"ja":"決してあきらめなかった。"}]}

Return only JSON in exactly that shape, one entry per numbered line."""

# 日本語（ひらがな・カタカナ・漢字）が 1 文字も無い答えは、訳になっていないとみなす（英文をそのまま返した、など）。
_JAPANESE = re.compile(r"[ぁ-んァ-ヺー一-龯々]")
_SPACES = re.compile(r"\s+")


class SourceNotFound(Exception):
    """ソースが無い、または他人の分。"""


class InvalidTranslationRequest(Exception):
    """頼み方が正しくない。message は利用者向けの日本語。"""


@dataclass(frozen=True)
class LineTranslation:
    cue_id: uuid.UUID
    status: str
    text: str


def list_translations(session: Session, user_id: uuid.UUID, source_id: uuid.UUID) -> list[LineTranslation]:
    """保存してある訳を返す。AI は呼ばない。"""
    source = sources_service.find_source(session, user_id, source_id)
    if source is None:
        raise SourceNotFound()
    rows = session.scalars(
        select(CueTranslation)
        .join(SubtitleCue, SubtitleCue.id == CueTranslation.cue_id)
        .where(SubtitleCue.source_id == source.id)
        .order_by(SubtitleCue.cue_index)
    ).all()
    return [_to_line(row) for row in rows]


def generate_translations(
    session: Session,
    user_id: uuid.UUID,
    source_id: uuid.UUID,
    cue_ids: list[uuid.UUID],
) -> list[LineTranslation]:
    """指定した行の訳を返す。まだ無い行だけを、1 回で AI に頼んで作る。

    AI を呼ぶ前に、今日の回数を数える（上限なら ai_usage.QuotaExceeded）。AI の失敗は
    groq_client.AiUnavailable / AiRateLimited のまま伝える。失敗したときは入口が確定しないので、回数も戻る。
    """
    source = sources_service.find_source(session, user_id, source_id)
    if source is None:
        raise SourceNotFound()
    unique_ids = list(dict.fromkeys(cue_ids))
    if not unique_ids:
        raise InvalidTranslationRequest("訳を作る字幕の行を指定してください。")
    if len(unique_ids) > MAX_BATCH:
        raise InvalidTranslationRequest(f"一度に頼めるのは {MAX_BATCH} 行までです。")

    cues = session.scalars(
        select(SubtitleCue)
        .where(SubtitleCue.source_id == source.id, SubtitleCue.id.in_(unique_ids))
        .order_by(SubtitleCue.cue_index)
    ).all()
    if len(cues) != len(unique_ids):
        # 他人のソースの行や、無い行が混ざっている。どれかは伝えない（あるかどうかを漏らさないため）。
        raise InvalidTranslationRequest("指定した字幕の行が見つかりません。")

    saved = _saved(session, unique_ids)
    missing = [cue for cue in cues if cue.id not in saved]
    if missing:
        if not groq_client.is_configured():
            raise groq_client.AiUnavailable("GROQ_API_KEY is not set")
        before, after = _context(session, source.id, missing)
        ai_usage.reserve(session)
        result = groq_client.chat_json(SYSTEM_PROMPT, user_prompt(missing, before, after))
        ai_usage.add_tokens(session, result.total_tokens)
        answers = _answers_by_index(result.content)
        model = get_settings().groq_model
        failed = 0
        for index, cue in enumerate(missing):
            text = clean_translation(answers.get(index))
            status = "ok" if text else "failed"
            failed += status == "failed"
            row = {"cue_id": cue.id, "status": status, "text": text, "model": model}
            # ほぼ同時に同じ行を頼まれても、先に保存した方を残す。
            session.execute(
                insert(CueTranslation).values(**row).on_conflict_do_nothing(index_elements=["cue_id"])
            )
        session.flush()
        logger.info(
            "translation generated: source_id=%s lines=%d failed=%d tokens=%d",
            source.id,
            len(missing),
            failed,
            result.total_tokens,
        )
        saved = _saved(session, unique_ids)
    return [_to_line(saved[cue.id]) for cue in cues if cue.id in saved]


def clean_translation(value: object) -> str:
    """AI の訳を整える。日本語が無い・空なら空文字（failed）。"""
    if not isinstance(value, str):
        return ""
    text = _SPACES.sub(" ", value).strip()
    if not _JAPANESE.search(text):
        return ""
    return text[:MAX_TEXT_LENGTH]


def user_prompt(cues: list[SubtitleCue], before: list[str], after: list[str]) -> str:
    # 行の中の改行は 1 行にまとめる。番号と本文の区切りがわからなくなるため。
    lines = [f"context before: {_one_line(text)}" for text in before]
    lines += [f"{index}: {_one_line(cue.text)}" for index, cue in enumerate(cues)]
    lines += [f"context after: {_one_line(text)}" for text in after]
    return "\n".join(lines)


def _one_line(text: str) -> str:
    return " ".join(text.split())


def _context(session: Session, source_id: uuid.UUID, cues: list[SubtitleCue]) -> tuple[list[str], list[str]]:
    """頼む行の前後 CONTEXT_LINES 行の本文。"""
    first = cues[0].cue_index
    last = cues[-1].cue_index
    before = session.scalars(
        select(SubtitleCue.text)
        .where(
            SubtitleCue.source_id == source_id,
            SubtitleCue.cue_index >= first - CONTEXT_LINES,
            SubtitleCue.cue_index < first,
        )
        .order_by(SubtitleCue.cue_index)
    ).all()
    after = session.scalars(
        select(SubtitleCue.text)
        .where(
            SubtitleCue.source_id == source_id,
            SubtitleCue.cue_index > last,
            SubtitleCue.cue_index <= last + CONTEXT_LINES,
        )
        .order_by(SubtitleCue.cue_index)
    ).all()
    return list(before), list(after)


def _answers_by_index(content: object) -> dict[int, object]:
    """AI の答えから、行の番号 → 訳を作る。{"lines": [...]} でも、配列だけでも読む（カタカナの試しで両方あった）。"""
    lines = content.get("lines") if isinstance(content, dict) else content
    if not isinstance(lines, list):
        return {}
    answers: dict[int, object] = {}
    for position, line in enumerate(lines):
        if not isinstance(line, dict):
            continue
        index = line.get("i", position)
        if isinstance(index, int) and index not in answers:
            answers[index] = line.get("ja")
    return answers


def _saved(session: Session, cue_ids: list[uuid.UUID]) -> dict[uuid.UUID, CueTranslation]:
    rows = session.scalars(select(CueTranslation).where(CueTranslation.cue_id.in_(cue_ids))).all()
    return {row.cue_id: row for row in rows}


def _to_line(row: CueTranslation) -> LineTranslation:
    return LineTranslation(cue_id=row.cue_id, status=row.status, text=row.text)
