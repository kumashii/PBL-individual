import logging
import uuid

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.errors import ApiError
from app.database import get_session
from app.models import Source, SubtitleCue, VocabularyItem
from app.schemas import (
    VocabularyDeleted,
    VocabularyItemCreate,
    VocabularyItemRead,
    VocabularyList,
)
from app.services import dictionary

router = APIRouter()
logger = logging.getLogger("vocabulary")


@router.post("/vocabulary", status_code=201, response_model=VocabularyItemRead)
def create_vocabulary_item(
    payload: VocabularyItemCreate,
    response: Response,
    session: Session = Depends(get_session),
) -> VocabularyItem:
    # 辞書で引くときと同じ形にそろえる。Hello と hello を別の単語として二重に保存しないため。
    try:
        word = dictionary.normalize_word(payload.word)
    except dictionary.InvalidWord as exc:
        raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc

    source_id = payload.source_id
    if payload.cue_id is not None:
        cue = session.get(SubtitleCue, payload.cue_id)
        if cue is None:
            raise ApiError(400, "INVALID_REQUEST", "出典のセリフが見つかりません。")
        if source_id is not None and cue.source_id != source_id:
            raise ApiError(400, "INVALID_REQUEST", "出典のセリフと動画が対応していません。")
        # セリフがわかれば出典の動画も決まるので、省略されていても埋める。単語帳から学習画面へ戻るのに使う。
        source_id = cue.source_id
    elif source_id is not None and session.get(Source, source_id) is None:
        raise ApiError(400, "INVALID_REQUEST", "出典の動画が見つかりません。")

    existing = _find_same(session, word, payload.cue_id)
    if existing is not None:
        # 二重保存はエラーにせず、すでにある 1 件を返す。201 と 200 で、新しく保存したかを見分けられる。
        response.status_code = 200
        return existing

    item = VocabularyItem(
        word=word,
        definition=_blank_to_none(payload.definition),
        pronunciation=_blank_to_none(payload.pronunciation),
        source_sentence=_blank_to_none(payload.source_sentence),
        source_id=source_id,
        cue_id=payload.cue_id,
    )
    session.add(item)
    try:
        session.commit()
    except IntegrityError:
        # 同じ保存がほぼ同時に 2 回届くと、確かめたあとに一意制約で弾かれる。そのときも、すでにある 1 件を返す。
        session.rollback()
        existing = _find_same(session, word, payload.cue_id)
        if existing is None:
            raise
        response.status_code = 200
        return existing
    session.refresh(item)
    logger.info("vocabulary saved: id=%s word=%s", item.id, item.word)
    return item


@router.get("/vocabulary", response_model=VocabularyList)
def list_vocabulary(session: Session = Depends(get_session)) -> VocabularyList:
    rows = session.scalars(
        select(VocabularyItem).order_by(
            VocabularyItem.created_at.desc(),
            VocabularyItem.id.desc(),
        )
    ).all()
    return VocabularyList(items=[VocabularyItemRead.model_validate(row) for row in rows])


@router.delete("/vocabulary/{item_id}", response_model=VocabularyDeleted)
def delete_vocabulary_item(
    item_id: uuid.UUID,
    session: Session = Depends(get_session),
) -> VocabularyDeleted:
    item = session.get(VocabularyItem, item_id)
    if item is None:
        raise ApiError(404, "NOT_FOUND", "指定された単語が見つかりません。")
    session.delete(item)
    session.commit()
    logger.info("vocabulary deleted: id=%s", item_id)
    return VocabularyDeleted(status="deleted", id=item_id)


def _find_same(session: Session, word: str, cue_id: uuid.UUID | None) -> VocabularyItem | None:
    # セリフのない保存（cue_id が NULL）は、一意制約と同じく重複とみなさない。
    if cue_id is None:
        return None
    return session.scalars(
        select(VocabularyItem).where(
            VocabularyItem.word == word,
            VocabularyItem.cue_id == cue_id,
        )
    ).first()


def _blank_to_none(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None
