"""ソース（取り込んだ動画・字幕ファイル）の一覧・取得・削除。持ち主の分だけを扱う（issue #37）。"""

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


def delete_source(session: Session, user_id: uuid.UUID, source_id: uuid.UUID) -> bool:
    """持ち主のソースを消す。無い・他人の分なら False。

    字幕の行・カタカナ・訳は DB の ON DELETE CASCADE で一緒に消える。
    単語帳の語は消さず、出どころ（source_id / cue_id）だけが空になる（ON DELETE SET NULL）。
    覚えた語まで消えると困るため。
    """
    source = find_source(session, user_id, source_id)
    if source is None:
        return False
    session.delete(source)
    return True
