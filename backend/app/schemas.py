from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class SourceCreate(BaseModel):
    title: str


class SourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_type: str
    title: str | None
    youtube_video_id: str | None
    original_filename: str | None
    language: str
    created_at: datetime


class SourceList(BaseModel):
    items: list[SourceRead]
