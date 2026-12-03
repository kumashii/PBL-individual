"""字幕の一文ごとの日本語訳の API（FR-007、issue #52）。

エラーの返し方は、カタカナ（app/api/katakana.py）とそろえる。1 日の回数はカタカナと共通（GET /api/ai/usage）。
"""

import math
import uuid
from dataclasses import asdict

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.api.errors import ApiError
from app.database import get_session
from app.models import User
from app.schemas import TranslationGenerate, TranslationList
from app.services import ai_usage, groq_client, translation

router = APIRouter()

SOURCE_NOT_FOUND_MESSAGE = "指定されたソースが見つかりません。"


@router.get("/sources/{source_id}/translations", response_model=TranslationList)
def list_translations(
    source_id: uuid.UUID,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
) -> TranslationList:
    try:
        lines = translation.list_translations(session, user.id, source_id)
    except translation.SourceNotFound as exc:
        raise ApiError(404, "NOT_FOUND", SOURCE_NOT_FOUND_MESSAGE) from exc
    return TranslationList.model_validate({"items": [asdict(line) for line in lines]})


@router.post("/sources/{source_id}/translations", response_model=TranslationList)
def generate_translations(
    source_id: uuid.UUID,
    payload: TranslationGenerate,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
) -> TranslationList:
    try:
        lines = translation.generate_translations(session, user.id, source_id, payload.cue_ids)
    except translation.SourceNotFound as exc:
        raise ApiError(404, "NOT_FOUND", SOURCE_NOT_FOUND_MESSAGE) from exc
    except translation.InvalidTranslationRequest as exc:
        raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc
    except ai_usage.QuotaExceeded as exc:
        raise ApiError(
            429,
            "AI_QUOTA_EXCEEDED",
            "今日の AI の使用回数が上限に達しました。明日になると、また訳を作れます。",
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
    return TranslationList.model_validate({"items": [asdict(line) for line in lines]})
