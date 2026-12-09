"""add avatar_animal and avatar_accessory to users

Revision ID: 0009_avatar
Revises: 0008_profile
Create Date: 2026-12-08

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0009_avatar"
down_revision: Union[str, Sequence[str], None] = "0008_profile"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # プロフィールのアイコン（issue #80）。絵はアプリに同梱し、ここには選んだものの名前だけを置く。
    # 選べる値は services で確かめる（動物や小物を足すたびに制約を作り直さなくて済むように、CHECK は付けない）。
    # 既存の人はまだ選んでいない（NULL）。列を足すだけなので、データは消えない。
    op.add_column("users", sa.Column("avatar_animal", sa.String(length=20), nullable=True))
    op.add_column("users", sa.Column("avatar_accessory", sa.String(length=20), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "avatar_accessory")
    op.drop_column("users", "avatar_animal")
