"""add display_name to users

Revision ID: 0008_profile
Revises: 0007_translation
Create Date: 2026-12-08

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0008_profile"
down_revision: Union[str, Sequence[str], None] = "0007_translation"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # プロフィールで本人が決める表示名（issue #76）。name は Neon Auth の値でログインのたびに上書きされるので、別の列にする。
    # 既存の人はまだ決めていない（NULL）。列を足すだけなので、データは消えない。
    op.add_column("users", sa.Column("display_name", sa.String(length=20), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "display_name")
