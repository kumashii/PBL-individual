import logging
import uuid

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.api.errors import ApiError
from app.database import get_session
from app.models import User, VocabularyItem
from app.schemas import (
    VocabularyDeleted,
    VocabularyItemCreate,
    VocabularyItemRead,
    VocabularyList,
    VocabularyReviewCreate,
)
from app.services import vocabulary

router = APIRouter()
logger = logging.getLogger("vocabulary")


@router.post("/vocabulary", status_code=201, response_model=VocabularyItemRead)
def create_vocabulary_item(
    payload: VocabularyItemCreate,
    response: Response,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
) -> VocabularyItem:
    try:
        result = vocabulary.save_item(
            session,
            user_id=user.id,
            word=payload.word,
            definition=payload.definition,
            pronunciation=payload.pronunciation,
            source_sentence=payload.source_sentence,
            source_id=payload.source_id,
            cue_id=payload.cue_id,
        )
    except vocabulary.InvalidVocabularyInput as exc:
        raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc

    if not result.created:
        # 二重保存はエラーにせず、すでにある 1 件を返す。201 と 200 で、新しく保存したかを見分けられる。
        response.status_code = 200
        return result.item

    session.commit()
    session.refresh(result.item)
    logger.info("vocabulary saved: id=%s word=%s", result.item.id, result.item.word)
    return result.item


@router.get("/vocabulary", response_model=VocabularyList)
def list_vocabulary(
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
) -> VocabularyList:
    items = vocabulary.list_items(session, user.id)
    return VocabularyList(items=[VocabularyItemRead.model_validate(item) for item in items])


@router.post("/vocabulary/{item_id}/review", response_model=VocabularyItemRead)
def review_vocabulary_item(
    item_id: uuid.UUID,
    payload: VocabularyReviewCreate,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
) -> VocabularyItem:
    item = vocabulary.record_review(session, user.id, item_id, payload.result)
    if item is None:
        raise ApiError(404, "NOT_FOUND", "指定された単語が見つかりません。")
    session.commit()
    session.refresh(item)
    logger.info("vocabulary reviewed: id=%s result=%s", item.id, item.review_status)
    return item


@router.delete("/vocabulary/{item_id}", response_model=VocabularyDeleted)
def delete_vocabulary_item(
    item_id: uuid.UUID,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
) -> VocabularyDeleted:
    if not vocabulary.delete_item(session, user.id, item_id):
        raise ApiError(404, "NOT_FOUND", "指定された単語が見つかりません。")
    session.commit()
    logger.info("vocabulary deleted: id=%s", item_id)
    return VocabularyDeleted(status="deleted", id=item_id)
