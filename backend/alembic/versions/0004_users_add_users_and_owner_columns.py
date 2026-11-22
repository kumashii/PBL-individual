"""add users table and owner columns (user_id) to sources and vocabulary_items

Revision ID: 0004_users
Revises: 0003_vocabulary_items
Create Date: 2026-11-23

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_users"
down_revision: Union[str, Sequence[str], None] = "0003_vocabulary_items"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # パスワードの列は置かない。ログインは Neon Auth に任せ、アプリは JWT の sub でひもづける（issue #37）。
    op.create_table(
        "users",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("auth_user_id", sa.String(length=255), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=True),
        sa.Column("name", sa.String(length=200), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("auth_user_id", name="uq_users_auth_user_id"),
    )

    # ログイン前に保存したデータは、誰の分かわからない。開発用のデータとして消してから、持ち主の列を必須にする
    # （issue #37。オーナーが 2026-11-23 に了承）。字幕は sources の ON DELETE CASCADE で一緒に消える。
    op.execute("DELETE FROM vocabulary_items")
    op.execute("DELETE FROM sources")

    op.add_column("sources", sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False))
    op.create_foreign_key(
        "fk_sources_user_id_users",
        "sources",
        "users",
        ["user_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index("ix_sources_user_id_created_at", "sources", ["user_id", "created_at"])

    op.add_column(
        "vocabulary_items",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
    )
    op.create_foreign_key(
        "fk_vocabulary_items_user_id_users",
        "vocabulary_items",
        "users",
        ["user_id"],
        ["id"],
        ondelete="CASCADE",
    )
    # 二重保存の判定を人ごとにする。別の人が同じ行の同じ単語を保存できるようにするため。
    op.drop_constraint("uq_vocabulary_items_word_cue_id", "vocabulary_items", type_="unique")
    op.create_unique_constraint(
        "uq_vocabulary_items_user_id_word_cue_id",
        "vocabulary_items",
        ["user_id", "word", "cue_id"],
    )
    op.create_index(
        "ix_vocabulary_items_user_id_created_at",
        "vocabulary_items",
        ["user_id", "created_at"],
    )


def downgrade() -> None:
    # 戻すと、人ごとに分けていたデータの持ち主がわからなくなる。開発用として、戻す前のデータも消す。
    op.execute("DELETE FROM vocabulary_items")
    op.execute("DELETE FROM sources")
    op.drop_index("ix_vocabulary_items_user_id_created_at", table_name="vocabulary_items")
    op.drop_constraint(
        "uq_vocabulary_items_user_id_word_cue_id",
        "vocabulary_items",
        type_="unique",
    )
    op.create_unique_constraint(
        "uq_vocabulary_items_word_cue_id",
        "vocabulary_items",
        ["word", "cue_id"],
    )
    op.drop_constraint("fk_vocabulary_items_user_id_users", "vocabulary_items", type_="foreignkey")
    op.drop_column("vocabulary_items", "user_id")
    op.drop_index("ix_sources_user_id_created_at", table_name="sources")
    op.drop_constraint("fk_sources_user_id_users", "sources", type_="foreignkey")
    op.drop_column("sources", "user_id")
    op.drop_table("users")
