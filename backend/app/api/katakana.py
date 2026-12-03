"""字幕のカタカナの読みと、AI の使用回数の API（FR-010 / FR-012、issue #49）。"""

import logging
import math
import uuid
from dataclasses import asdict

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.api.errors import ApiError
from app.database import get_session
from app.models import User
from app.schemas import AiUsageRead, KatakanaGenerate, KatakanaList
from app.services import ai_usage, groq_client, katakana

router = APIRouter()
logger = logging.getLogger("katakana")

SOURCE_NOT_FOUND_MESSAGE = "指定されたソースが見つかりません。"


@router.get("/sources/{source_id}/katakana", response_model=KatakanaList)
def list_katakana(
    source_id: uuid.UUID,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
) -> KatakanaList:
    try:
        readings = katakana.list_readings(session, user.id, source_id)
    except katakana.SourceNotFound as exc:
        raise ApiError(404, "NOT_FOUND", SOURCE_NOT_FOUND_MESSAGE) from exc
    return KatakanaList.model_validate({"items": [asdict(r) for r in readings]})


@router.post("/sources/{source_id}/katakana", response_model=KatakanaList)
def generate_katakana(
    source_id: uuid.UUID,
    payload: KatakanaGenerate,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
) -> KatakanaList:
    try:
        readings = katakana.generate_readings(session, user.id, source_id, payload.cue_ids)
    except katakana.SourceNotFound as exc:
        raise ApiError(404, "NOT_FOUND", SOURCE_NOT_FOUND_MESSAGE) from exc
    except katakana.InvalidKatakanaRequest as exc:
        raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc
    except ai_usage.QuotaExceeded as exc:
        raise ApiError(
            429,
            "AI_QUOTA_EXCEEDED",
            "今日の AI の使用回数が上限に達しました。明日になると、また読みを作れます。",
        ) from exc
    except groq_client.AiRateLimited as exc:
        # 1 分あたりの上限。画面は少し待ってから頼み直す。
        seconds = math.ceil(exc.retry_after_seconds)
        raise ApiError(
            429,
            "AI_RATE_LIMITED",
            f"AI が混み合っています。{seconds} 秒ほど待ってから、もう一度試してください。",
        ) from exc
    except groq_client.AiUnavailable as exc:
        raise ApiError(
            502,
            "EXTERNAL_API_ERROR",
            "AI のサービスにつながりませんでした。時間をおいて、もう一度試してください。",
        ) from exc
    session.commit()
    return KatakanaList.model_validate({"items": [asdict(r) for r in readings]})


@router.get("/ai/usage", response_model=AiUsageRead)
def get_ai_usage(
    _user: User = Depends(current_user),
    session: Session = Depends(get_session),
) -> AiUsageRead:
    usage = ai_usage.current(session)
    return AiUsageRead(date=usage.date, used=usage.used, limit=usage.limit, remaining=usage.remaining)
