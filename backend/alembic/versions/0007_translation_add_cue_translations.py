"""add cue_translations table

Revision ID: 0007_translation
Revises: 0006_katakana
Create Date: 2026-11-23

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007_translation"
down_revision: Union[str, Sequence[str], None] = "0006_katakana"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 字幕の 1 行ごとの日本語訳（issue #52）。字幕の行が消えたら一緒に消す。
    op.create_table(
        "cue_translations",
        sa.Column("cue_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("text", sa.Text(), server_default=sa.text("''"), nullable=False),
        sa.Column("model", sa.String(length=100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("status IN ('ok', 'failed')", name="ck_cue_translations_status"),
        sa.ForeignKeyConstraint(
            ["cue_id"], ["subtitle_cues.id"], name="fk_cue_translations_cue_id_subtitle_cues", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("cue_id"),
    )


def downgrade() -> None:
    op.drop_table("cue_translations")
