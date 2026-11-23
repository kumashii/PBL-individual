"""単語帳の保存・一覧・削除と、復習カードの結果の記録の中身。

API の入口（app/api/vocabulary.py）からも、テストからも呼べるようにする（docs/workflow-rules.md「コードの書き方」）。
保存の確定（commit）はしない。入口がまとめて行う。
どの関数も、ログイン中の利用者（user_id）の分だけを扱う（issue #37）。
"""

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Source, SubtitleCue, VocabularyItem
from app.services import dictionary


class InvalidVocabularyInput(Exception):
    """保存できない入力のとき。message は利用者向けの日本語。"""


@dataclass(frozen=True)
class SaveResult:
    item: VocabularyItem
    # False なら、同じ字幕行の同じ単語がすでにあり、新しくは保存していない。
    created: bool


def save_item(
    session: Session,
    *,
    user_id: uuid.UUID,
    word: str,
    definition: str | None,
    pronunciation: str | None,
    source_sentence: str | None,
    source_id: uuid.UUID | None,
    cue_id: uuid.UUID | None,
) -> SaveResult:
    # 辞書で引くときと同じ形にそろえる。Hello と hello を別の単語として二重に保存しないため。
    try:
        normalized = dictionary.normalize_word(word)
    except dictionary.InvalidWord as exc:
        raise InvalidVocabularyInput(str(exc)) from exc

    resolved_source_id = _resolve_source_id(session, user_id, source_id, cue_id)

    existing = _find_same(session, user_id, normalized, cue_id)
    if existing is not None:
        return SaveResult(item=existing, created=False)

    item = VocabularyItem(
        user_id=user_id,
        word=normalized,
        definition=_blank_to_none(definition),
        pronunciation=_blank_to_none(pronunciation),
        source_sentence=_blank_to_none(source_sentence),
        source_id=resolved_source_id,
        cue_id=cue_id,
    )
    try:
        # 同じ保存がほぼ同時に 2 回届くと、上で確かめたあとに一意制約で弾かれる。
        # セーブポイントの中で書き込み、弾かれたらそこだけを取り消して、すでにある 1 件を返す。
        # commit はしないので、入口が確定するまで、ほかの処理の結果は残る。
        with session.begin_nested():
            session.add(item)
            session.flush()
    except IntegrityError:
        existing = _find_same(session, user_id, normalized, cue_id)
        if existing is None:
            raise
        return SaveResult(item=existing, created=False)
    return SaveResult(item=item, created=True)


def list_items(session: Session, user_id: uuid.UUID) -> list[VocabularyItem]:
    return list(
        session.scalars(
            select(VocabularyItem)
            .where(VocabularyItem.user_id == user_id)
            .order_by(
                VocabularyItem.created_at.desc(),
                VocabularyItem.id.desc(),
            )
        ).all()
    )


def record_review(
    session: Session,
    user_id: uuid.UUID,
    item_id: uuid.UUID,
    result: str,
) -> VocabularyItem | None:
    """復習カードの答え（known: 覚えた / learning: まだ）を記録する（issue #45）。

    見つからない・他人の分なら None（他人の ID があるかを外に漏らさないため）。
    何度答えても、最後の答えで上書きする。履歴は持たない（間隔反復は入れないとオーナーと決めたため）。
    """
    item = _find_own(session, user_id, item_id)
    if item is None:
        return None
    item.review_status = result
    item.last_reviewed_at = datetime.now(timezone.utc)
    session.flush()
    return item


def delete_item(session: Session, user_id: uuid.UUID, item_id: uuid.UUID) -> bool:
    """1 件を消す。見つからない・他人の分なら False（他人の ID があるかを外に漏らさないため）。"""
    item = _find_own(session, user_id, item_id)
    if item is None:
        return False
    session.delete(item)
    return True


def _find_own(session: Session, user_id: uuid.UUID, item_id: uuid.UUID) -> VocabularyItem | None:
    item = session.get(VocabularyItem, item_id)
    if item is None or item.user_id != user_id:
        return None
    return item


def _resolve_source_id(
    session: Session,
    user_id: uuid.UUID,
    source_id: uuid.UUID | None,
    cue_id: uuid.UUID | None,
) -> uuid.UUID | None:
    """出典を確かめ、保存する source_id を決める。出典にできるのは自分のソースだけ。

    他人のソースやセリフは、無いときと同じ扱いにする（あるかどうかを外に漏らさないため）。
    """
    if cue_id is not None:
        cue = session.get(SubtitleCue, cue_id)
        if cue is None or cue.source.user_id != user_id:
            raise InvalidVocabularyInput("出典のセリフが見つかりません。")
        if source_id is not None and cue.source_id != source_id:
            raise InvalidVocabularyInput("出典のセリフと動画が対応していません。")
        # セリフがわかれば出典の動画も決まるので、省略されていても埋める。単語帳から学習画面へ戻るのに使う。
        return cue.source_id
    if source_id is not None and not _owns_source(session, user_id, source_id):
        raise InvalidVocabularyInput("出典の動画が見つかりません。")
    return source_id


def _owns_source(session: Session, user_id: uuid.UUID, source_id: uuid.UUID) -> bool:
    source = session.get(Source, source_id)
    return source is not None and source.user_id == user_id


def _find_same(
    session: Session,
    user_id: uuid.UUID,
    word: str,
    cue_id: uuid.UUID | None,
) -> VocabularyItem | None:
    # セリフのない保存（cue_id が NULL）は、一意制約と同じく重複とみなさない。
    if cue_id is None:
        return None
    return session.scalars(
        select(VocabularyItem).where(
            VocabularyItem.user_id == user_id,
            VocabularyItem.word == word,
            VocabularyItem.cue_id == cue_id,
        )
    ).first()


def _blank_to_none(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None
