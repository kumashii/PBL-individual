"""create vocabulary_items table

Revision ID: 0003_vocabulary_items
Revises: 0002_subtitle_cues
Create Date: 2026-11-22

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_vocabulary_items"
down_revision: Union[str, Sequence[str], None] = "0002_subtitle_cues"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "vocabulary_items",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("word", sa.String(length=200), nullable=False),
        sa.Column("definition", sa.Text(), nullable=True),
        sa.Column("pronunciation", sa.String(length=200), nullable=True),
        sa.Column("source_sentence", sa.Text(), nullable=True),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("cue_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        # 動画や字幕を消しても、単語帳の単語は残す。出典が消えたことは NULL でわかる。
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["sources.id"],
            name="fk_vocabulary_items_source_id_sources",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["cue_id"],
            ["subtitle_cues.id"],
            name="fk_vocabulary_items_cue_id_subtitle_cues",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        # 同じ字幕行の同じ単語を二重に保存しない（issue #6）。cue_id が NULL の行どうしは重複とみなさない。
        sa.UniqueConstraint("word", "cue_id", name="uq_vocabulary_items_word_cue_id"),
    )
    op.create_index("ix_vocabulary_items_created_at", "vocabulary_items", ["created_at"])
    op.create_index("ix_vocabulary_items_word", "vocabulary_items", ["word"])


def downgrade() -> None:
    op.drop_table("vocabulary_items")
