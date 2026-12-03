"""ソース（取り込んだ動画・字幕ファイル）の一覧と取得。持ち主の分だけを扱う（issue #37）。"""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Source


def list_sources(session: Session, user_id: uuid.UUID) -> list[Source]:
    return list(
        session.scalars(
            select(Source)
            .where(Source.user_id == user_id)
            .order_by(Source.created_at.desc(), Source.id.desc())
        ).all()
    )


def find_source(session: Session, user_id: uuid.UUID, source_id: uuid.UUID) -> Source | None:
    """持ち主のソースを返す。無い・他人の分は、どちらも None（他人の ID があるかを外に漏らさないため）。"""
    source = session.get(Source, source_id)
    if source is None or source.user_id != user_id:
        return None
    return source
