"""add review columns (review_status, last_reviewed_at) to vocabulary_items

Revision ID: 0005_vocabulary_review
Revises: 0004_users
Create Date: 2026-11-23

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0005_vocabulary_review"
down_revision: Union[str, Sequence[str], None] = "0004_users"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 復習カード（FR-006、issue #45）で「覚えた / まだ」を記録する。
    # 既存の行は、まだ一度も答えていない（unknown）にする。列を足すだけなので、データは消えない。
    op.add_column(
        "vocabulary_items",
        sa.Column(
            "review_status",
            sa.String(length=16),
            server_default=sa.text("'unknown'"),
            nullable=False,
        ),
    )
    op.add_column(
        "vocabulary_items",
        sa.Column("last_reviewed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_check_constraint(
        "ck_vocabulary_items_review_status",
        "vocabulary_items",
        "review_status IN ('unknown', 'learning', 'known')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_vocabulary_items_review_status", "vocabulary_items", type_="check")
    op.drop_column("vocabulary_items", "last_reviewed_at")
    op.drop_column("vocabulary_items", "review_status")
