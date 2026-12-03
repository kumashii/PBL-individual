"""create subtitle_cues table

Revision ID: 0002_subtitle_cues
Revises: 0001_sources
Create Date: 2026-11-21

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_subtitle_cues"
down_revision: Union[str, Sequence[str], None] = "0001_sources"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "subtitle_cues",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("cue_index", sa.Integer(), nullable=False),
        sa.Column("start_ms", sa.Integer(), nullable=False),
        sa.Column("end_ms", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("end_ms >= start_ms", name="ck_subtitle_cues_end_after_start"),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["sources.id"],
            name="fk_subtitle_cues_source_id_sources",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "source_id",
            "cue_index",
            name="uq_subtitle_cues_source_id_cue_index",
        ),
    )
    op.create_index(
        "ix_subtitle_cues_source_id_start_ms",
        "subtitle_cues",
        ["source_id", "start_ms"],
    )


def downgrade() -> None:
    op.drop_table("subtitle_cues")
