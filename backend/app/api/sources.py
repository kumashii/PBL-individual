import logging

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.errors import ApiError
from app.database import get_session
from app.models import Source
from app.schemas import SourceCreate, SourceList, SourceRead

router = APIRouter()
logger = logging.getLogger("sources")

PROVISIONAL_SOURCE_TYPE = "file"
TITLE_MAX_LENGTH = 500


def normalize_title(title: str) -> str:
    stripped = title.strip()
    if not stripped:
        raise ApiError(400, "INVALID_REQUEST", "表示名を入力してください。")
    if len(stripped) > TITLE_MAX_LENGTH:
        raise ApiError(
            400,
            "INVALID_REQUEST",
            "表示名は500文字以内にしてください。",
        )
    return stripped


@router.get("/sources", response_model=SourceList)
def list_sources(session: Session = Depends(get_session)) -> SourceList:
    rows = session.scalars(
        select(Source).order_by(Source.created_at.desc(), Source.id.desc())
    ).all()
    return SourceList(items=[SourceRead.model_validate(row) for row in rows])


@router.post("/sources", status_code=201, response_model=SourceRead)
def create_source(
    payload: SourceCreate,
    session: Session = Depends(get_session),
) -> Source:
    title = normalize_title(payload.title)
    source = Source(
        source_type=PROVISIONAL_SOURCE_TYPE,
        title=title,
        language="en",
    )
    session.add(source)
    session.commit()
    session.refresh(source)
    logger.info("source created: id=%s", source.id)
    return source
