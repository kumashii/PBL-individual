"""create sources table

Revision ID: 0001_sources
Revises:
Create Date: 2026-11-21

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_sources"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "sources",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("source_type", sa.String(length=20), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=True),
        sa.Column("youtube_video_id", sa.String(length=32), nullable=True),
        sa.Column("original_filename", sa.String(length=500), nullable=True),
        sa.Column(
            "language",
            sa.String(length=16),
            server_default=sa.text("'en'"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "source_type IN ('youtube', 'file')",
            name="ck_sources_source_type",
        ),
        sa.CheckConstraint(
            "source_type <> 'youtube' OR youtube_video_id IS NOT NULL",
            name="ck_sources_youtube_video_id",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_sources_youtube_video_id",
        "sources",
        ["youtube_video_id"],
    )
    op.create_index("ix_sources_created_at", "sources", ["created_at"])


def downgrade() -> None:
    op.drop_table("sources")
