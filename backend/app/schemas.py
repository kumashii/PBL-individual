from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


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


class YoutubeSourceCreate(BaseModel):
    url: str | None = Field(default=None, max_length=2048)
    video_id: str | None = Field(default=None, max_length=64)


class SourceImportResult(SourceRead):
    """字幕を取り込んだ結果。保存したソースと、保存した字幕の件数を返す。"""

    cue_count: int


class SubtitleCueRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    cue_index: int
    start_ms: int
    end_ms: int
    text: str


class SourceDetail(SourceRead):
    cues: list[SubtitleCueRead]


class DictionaryMeaning(BaseModel):
    part_of_speech: str | None
    definitions: list[str]


class DictionaryEntryRead(BaseModel):
    word: str
    pronunciation: str | None
    meanings: list[DictionaryMeaning]
