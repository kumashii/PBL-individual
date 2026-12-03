"""add cue_katakana and ai_usage_daily tables

Revision ID: 0006_katakana
Revises: 0005_vocabulary_review
Create Date: 2026-11-23

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006_katakana"
down_revision: Union[str, Sequence[str], None] = "0005_vocabulary_review"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 字幕の 1 行ごとのカタカナの読み（issue #49）。字幕の行が消えたら一緒に消す。
    op.create_table(
        "cue_katakana",
        sa.Column("cue_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("chunks", postgresql.JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("model", sa.String(length=100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("status IN ('ok', 'failed')", name="ck_cue_katakana_status"),
        sa.ForeignKeyConstraint(
            ["cue_id"], ["subtitle_cues.id"], name="fk_cue_katakana_cue_id_subtitle_cues", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("cue_id"),
    )
    # AI を呼んだ回数の 1 日ごとの合計（FR-012）。設計書 2 章で予定していた表に、使ったトークン数を足した。
    op.create_table(
        "ai_usage_daily",
        sa.Column("usage_date", sa.Date(), nullable=False),
        sa.Column("request_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("token_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("request_count >= 0", name="ck_ai_usage_daily_request_count"),
        sa.PrimaryKeyConstraint("usage_date"),
    )


def downgrade() -> None:
    op.drop_table("ai_usage_daily")
    op.drop_table("cue_katakana")
