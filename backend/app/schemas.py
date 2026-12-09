from datetime import date as date_type
from datetime import datetime
from typing import Literal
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
    japanese_meanings: list[str]
    # 変化形を元の形で引いたとき（failed → fail）だけ入る（issue #43）。
    base_form: str | None = None
    inflection: str | None = None


class VocabularyItemCreate(BaseModel):
    # 長さの上限は列に合わせる。本文の列（TEXT）にも、画面から送る量に見合った上限を付ける。
    word: str = Field(max_length=200)
    definition: str | None = Field(default=None, max_length=5000)
    pronunciation: str | None = Field(default=None, max_length=200)
    source_sentence: str | None = Field(default=None, max_length=5000)
    source_id: UUID | None = None
    cue_id: UUID | None = None


class VocabularyItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    word: str
    definition: str | None
    pronunciation: str | None
    source_sentence: str | None
    source_id: UUID | None
    cue_id: UUID | None
    created_at: datetime
    # 復習カードの結果（issue #45）。unknown（まだ答えていない）/ learning（まだ）/ known（覚えた）。
    review_status: Literal["unknown", "learning", "known"]
    last_reviewed_at: datetime | None


class VocabularyReviewCreate(BaseModel):
    # 知らない項目は弾く。打ち間違えた項目名を黙って無視しないため。
    model_config = ConfigDict(extra="forbid")

    # 答えは「覚えた」（known）か「まだ」（learning）だけ。unknown には戻せない。
    result: Literal["known", "learning"]


class VocabularyList(BaseModel):
    items: list[VocabularyItemRead]


class SourceDeleted(BaseModel):
    status: str
    id: UUID


class VocabularyDeleted(BaseModel):
    status: str
    id: UUID


# 字幕のカタカナの読み（issue #49）


class KatakanaChunk(BaseModel):
    # 字幕の本文の中の位置（start は含む、end は含まない）。画面はこの位置で本文を切り分けて、上に読みを振る。
    start: int
    end: int
    kana: str


class KatakanaLine(BaseModel):
    cue_id: UUID
    # ok: 読みがある / failed: AI の答えが字幕と合わず、読みを作れなかった
    status: Literal["ok", "failed"]
    chunks: list[KatakanaChunk]


class KatakanaList(BaseModel):
    items: list[KatakanaLine]


class KatakanaGenerate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cue_ids: list[UUID] = Field(min_length=1)


class TranslationLine(BaseModel):
    cue_id: UUID
    # ok: 訳がある / failed: AI の答えにこの行の訳が無く、作れなかった
    status: Literal["ok", "failed"]
    text: str


class TranslationList(BaseModel):
    items: list[TranslationLine]


class TranslationGenerate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cue_ids: list[UUID] = Field(min_length=1)


class AiUsageRead(BaseModel):
    date: date_type
    used: int
    limit: int
    remaining: int



# プロフィール（issue #76）


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # 空・長すぎる・使えない文字の確かめは services でまとめて行い、理由ごとの日本語を返す。
    # ここの上限は、とても長い本文をそのまま受け取らないための守りだけ。
    display_name: str = Field(max_length=1000)


class ProfileWeekRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    week_start: date_type
    saved: int
    total: int


class ProfileStatsRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    vocabulary_count: int
    reviewed_count: int
    known_count: int
    learning_count: int
    unreviewed_count: int
    weeks: list[ProfileWeekRead]


class AvatarRead(BaseModel):
    # 選んだ動物（未設定なら null で、頭文字の丸を出す）と、今つけて見せる小物（issue #80）。
    animal: str | None
    accessory: str | None


class AccessoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key: str
    unlocked: bool
    # 使えるようになる条件。"vocabulary"（単語帳の単語数）か "known"（覚えた数）。最初から使えるものは null。
    requirement_kind: Literal["vocabulary", "known"] | None
    requirement_count: int


class AvatarUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # 選べる名前かどうかは services で確かめ、理由ごとの日本語を返す。ここは長すぎる値を受け取らない守りだけ。
    # どちらも省略させない（省略を null と同じに扱うと、動物だけ送ったときに保存済みの小物が黙って消えるため）。
    # 未設定に戻すときは、null をはっきり送る。
    animal: str | None = Field(max_length=50)
    accessory: str | None = Field(max_length=50)


class ProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    email: str | None
    display_name: str | None
    avatar: AvatarRead
    accessories: list[AccessoryRead]
    stats: ProfileStatsRead
