import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy import text as sql_text
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Source(Base):
    __tablename__ = "sources"
    __table_args__ = (
        CheckConstraint(
            "source_type IN ('youtube', 'file')",
            name="ck_sources_source_type",
        ),
        CheckConstraint(
            "source_type <> 'youtube' OR youtube_video_id IS NOT NULL",
            name="ck_sources_youtube_video_id",
        ),
        Index("ix_sources_youtube_video_id", "youtube_video_id"),
        Index("ix_sources_created_at", "created_at"),
        Index("ix_sources_user_id_created_at", "user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    # 取り込んだ人。取り込み履歴と字幕も学習データなので、人ごとに分ける（issue #37）。
    user_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", name="fk_sources_user_id_users", ondelete="CASCADE"),
    )
    source_type: Mapped[str] = mapped_column(String(20))
    title: Mapped[str | None] = mapped_column(String(500))
    youtube_video_id: Mapped[str | None] = mapped_column(String(32))
    original_filename: Mapped[str | None] = mapped_column(String(500))
    language: Mapped[str] = mapped_column(String(16), server_default=text("'en'"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("now()"),
    )

    cues: Mapped[list["SubtitleCue"]] = relationship(
        back_populates="source",
        order_by="SubtitleCue.cue_index",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class SubtitleCue(Base):
    __tablename__ = "subtitle_cues"
    __table_args__ = (
        UniqueConstraint(
            "source_id",
            "cue_index",
            name="uq_subtitle_cues_source_id_cue_index",
        ),
        CheckConstraint("end_ms >= start_ms", name="ck_subtitle_cues_end_after_start"),
        Index("ix_subtitle_cues_source_id_start_ms", "source_id", "start_ms"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        primary_key=True,
        server_default=sql_text("gen_random_uuid()"),
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "sources.id",
            name="fk_subtitle_cues_source_id_sources",
            ondelete="CASCADE",
        ),
    )
    cue_index: Mapped[int] = mapped_column(Integer)
    start_ms: Mapped[int] = mapped_column(Integer)
    end_ms: Mapped[int] = mapped_column(Integer)
    # 列名 text が sqlalchemy.text を隠すため、このクラスでは sql_text を使う。
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=sql_text("now()"),
    )

    source: Mapped[Source] = relationship(back_populates="cues")


class VocabularyItem(Base):
    __tablename__ = "vocabulary_items"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "word",
            "cue_id",
            name="uq_vocabulary_items_user_id_word_cue_id",
        ),
        Index("ix_vocabulary_items_created_at", "created_at"),
        Index("ix_vocabulary_items_user_id_created_at", "user_id", "created_at"),
        Index("ix_vocabulary_items_word", "word"),
        CheckConstraint(
            "review_status IN ('unknown', 'learning', 'known')",
            name="ck_vocabulary_items_review_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", name="fk_vocabulary_items_user_id_users", ondelete="CASCADE"),
    )
    word: Mapped[str] = mapped_column(String(200))
    definition: Mapped[str | None] = mapped_column(Text)
    pronunciation: Mapped[str | None] = mapped_column(String(200))
    source_sentence: Mapped[str | None] = mapped_column(Text)
    source_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "sources.id",
            name="fk_vocabulary_items_source_id_sources",
            ondelete="SET NULL",
        ),
    )
    cue_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "subtitle_cues.id",
            name="fk_vocabulary_items_cue_id_subtitle_cues",
            ondelete="SET NULL",
        ),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("now()"),
    )
    # 復習カードの結果（issue #45）。unknown: まだ一度も答えていない / learning: 「まだ」/ known: 「覚えた」。
    review_status: Mapped[str] = mapped_column(String(16), server_default=text("'unknown'"))
    last_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class User(Base):
    """アプリの利用者。パスワードは持たない（ログインは Neon Auth に任せる。issue #37）。"""

    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("auth_user_id", name="uq_users_auth_user_id"),)

    id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    # Neon Auth の利用者 ID（JWT の sub）。アプリの利用者とひもづけるキー。
    auth_user_id: Mapped[str] = mapped_column(String(255))
    # 表示用。正はいつも Neon Auth の側にあり、ログインのたびに JWT の値で更新する。
    email: Mapped[str | None] = mapped_column(String(320))
    name: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("now()"),
    )
