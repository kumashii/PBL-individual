"""テストの共通設定。

開発用の DB を汚さないよう、同じ PostgreSQL の中にテスト専用の DB
（開発用の DB 名の末尾に ``_test`` を付けたもの）を作り、Alembic の
マイグレーションを当ててから使う。

各テストは 1 つのトランザクションの中で動き、終わったらロールバックする。
API の中の ``session.commit()`` はセーブポイントの確定になるため、
テストで保存した行はテスト用の DB にも残らない。
"""

import os
from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.orm import Session

from app.config import Settings

TEST_DB_SUFFIX = "_test"


def _to_test_url(base: URL) -> URL:
    if base.database is None:
        raise RuntimeError("DATABASE_URL に DB 名がありません。")
    if base.database.endswith(TEST_DB_SUFFIX):
        return base
    return base.set(database=f"{base.database}{TEST_DB_SUFFIX}")


BASE_DATABASE_URL = make_url(Settings().database_url)
TEST_DATABASE_URL = _to_test_url(BASE_DATABASE_URL)

# app.database は import した時点で DATABASE_URL から接続を作る。
# /api/health も同じ接続を使うため、アプリを import する前にテスト用の DB へ向け直す。
os.environ["DATABASE_URL"] = TEST_DATABASE_URL.render_as_string(hide_password=False)

from fastapi.testclient import TestClient  # noqa: E402

from app.database import engine, get_session  # noqa: E402
from app.main import app  # noqa: E402

assert engine.url.database == TEST_DATABASE_URL.database, "テスト用の DB 以外には接続しない"


def _create_test_database() -> None:
    """テスト用の DB が無ければ作る。CREATE DATABASE はトランザクションの外で実行する。"""
    admin_engine = create_engine(BASE_DATABASE_URL, isolation_level="AUTOCOMMIT")
    try:
        with admin_engine.connect() as connection:
            exists = connection.scalar(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": TEST_DATABASE_URL.database},
            )
            if not exists:
                # DB 名は識別子なので、バインド変数ではなく引用符で囲んで渡す。
                connection.execute(
                    text(f'CREATE DATABASE "{TEST_DATABASE_URL.database}"')
                )
    finally:
        admin_engine.dispose()


def _upgrade_test_database() -> None:
    """本番と同じマイグレーションで表を作る。env.py は DATABASE_URL を読む。"""
    config = Config()
    config.set_main_option(
        "script_location",
        os.path.join(os.path.dirname(os.path.dirname(__file__)), "alembic"),
    )
    command.upgrade(config, "head")


@pytest.fixture(scope="session", autouse=True)
def _prepare_test_database() -> Iterator[None]:
    _create_test_database()
    _upgrade_test_database()
    yield
    engine.dispose()


@pytest.fixture
def db_session() -> Iterator[Session]:
    """テストごとのセッション。終わったら外側のトランザクションをロールバックする。"""
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(
        bind=connection,
        join_transaction_mode="create_savepoint",
        autoflush=False,
        expire_on_commit=False,
    )
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def client(db_session: Session) -> Iterator[TestClient]:
    """API が db_session を使うように差し替えた TestClient。"""

    def override_get_session() -> Iterator[Session]:
        yield db_session

    app.dependency_overrides[get_session] = override_get_session
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
