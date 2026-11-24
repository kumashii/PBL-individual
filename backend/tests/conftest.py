"""テストの共通設定。

開発用の DB を汚さないよう、同じ PostgreSQL の中にテスト専用の DB
（開発用の DB 名の末尾に ``_test`` を付けたもの）を作り、Alembic の
マイグレーションを当ててから使う。

各テストは 1 つのトランザクションの中で動き、終わったらロールバックする。
API の中の ``session.commit()`` はセーブポイントの確定になるため、
テストで保存した行はテスト用の DB にも残らない。

ログイン（issue #37）は、テスト用の Ed25519 の鍵で通行証（JWT）を作って確かめる。
Neon Auth には接続しない。公開鍵を返す ``app.services.auth.signing_key_for`` を差し替える。
``client`` は利用者 A としてログインした状態で使う。ログインなしや別の人は、ヘッダーを渡して試す。
"""

import os
import time
from collections.abc import Callable, Iterator

import jwt
import pytest
from alembic import command
from alembic.config import Config
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.orm import Session

from app.config import Settings, get_settings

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
# ログインの設定もテスト用にする。手元の .env に本物の Auth URL があっても使わない。
TEST_AUTH_BASE_URL = "https://auth.test.invalid/neondb/auth"
TEST_AUTH_ORIGIN = "https://auth.test.invalid"
os.environ["NEON_AUTH_BASE_URL"] = TEST_AUTH_BASE_URL
os.environ["APP_ENV"] = "test"
# テストでは本物の Groq を呼ばない。手元の .env にキーがあっても空にし、AI を使うテストは差し替えたうえでキーを入れる。
os.environ["GROQ_API_KEY"] = ""
os.environ["GROQ_MODEL"] = "openai/gpt-oss-120b"
os.environ["GROQ_DAILY_REQUEST_LIMIT"] = "800"

from fastapi.testclient import TestClient  # noqa: E402

from app.database import engine, get_session  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402
from app.services import auth  # noqa: E402

# テスト用の鍵。Neon Auth と同じ EdDSA（Ed25519）で署名する。
TEST_PRIVATE_KEY = Ed25519PrivateKey.generate()
# 利用者 A（client の既定）と B（他人のデータが見えないことを確かめる相手）。
USER_A_SUB = "auth-user-a"
USER_B_SUB = "auth-user-b"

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


def make_token(
    sub: str = USER_A_SUB,
    *,
    key: Ed25519PrivateKey = TEST_PRIVATE_KEY,
    expires_in: int = 15 * 60,
    **claims: object,
) -> str:
    """Neon Auth と同じ形の通行証を作る。claims で iss / aud / email などを上書きできる。"""
    now = int(time.time())
    payload: dict[str, object] = {
        "sub": sub,
        "email": f"{sub}@example.com",
        "name": sub,
        "iat": now,
        "exp": now + expires_in,
        "iss": TEST_AUTH_ORIGIN,
        "aud": TEST_AUTH_ORIGIN,
    }
    payload.update(claims)
    return jwt.encode(payload, key, algorithm="EdDSA", headers={"kid": "test-key"})


def auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(autouse=True)
def _test_signing_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """公開鍵を Neon Auth から取らず、テスト用の鍵の公開鍵を返す。"""
    monkeypatch.setattr(auth, "signing_key_for", lambda _token: TEST_PRIVATE_KEY.public_key())


@pytest.fixture(autouse=True)
def _no_real_supadata(monkeypatch: pytest.MonkeyPatch) -> None:
    """手元の .env に Supadata のキーがあっても、テストでは本物を呼ばない（月の回数を使うため）。"""
    monkeypatch.setattr(get_settings(), "supadata_api_key", "")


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
def user(db_session: Session) -> User:
    """利用者 A。client の通行証の sub と同じ。テストで行を直接入れるときの持ち主にする。"""
    row = User(auth_user_id=USER_A_SUB, email=f"{USER_A_SUB}@example.com", name=USER_A_SUB)
    db_session.add(row)
    db_session.commit()
    return row


@pytest.fixture
def other_user(db_session: Session) -> User:
    """利用者 B。"""
    row = User(auth_user_id=USER_B_SUB, email=f"{USER_B_SUB}@example.com", name=USER_B_SUB)
    db_session.add(row)
    db_session.commit()
    return row


@pytest.fixture
def anon_client(db_session: Session) -> Iterator[TestClient]:
    """API が db_session を使うように差し替えた TestClient。通行証は付けない。"""

    def override_get_session() -> Iterator[Session]:
        yield db_session

    app.dependency_overrides[get_session] = override_get_session
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def client(anon_client: TestClient, user: User) -> TestClient:
    """利用者 A としてログインした TestClient。"""
    anon_client.headers.update(auth_header(make_token(USER_A_SUB)))
    return anon_client


@pytest.fixture
def token_factory() -> Callable[..., str]:
    return make_token
