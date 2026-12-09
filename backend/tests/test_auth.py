"""ログイン（issue #37）のテスト。通行証（JWT）の確認と、利用者ごとにデータを分けることを確かめる。"""

import uuid

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import Source, SubtitleCue, User, VocabularyItem
from app.services import auth
from app.services.auth import signing_key_for as real_signing_key_for
from tests.conftest import (
    TEST_AUTH_BASE_URL,
    TEST_PRIVATE_KEY,
    USER_A_SUB,
    USER_B_SUB,
    auth_header,
    make_token,
)

# ログインが要る API（代表的な呼び方）。
PROTECTED = [
    ("GET", "/api/sources", None),
    ("POST", "/api/sources", {"title": "x"}),
    ("POST", "/api/sources/youtube", {"video_id": "jNQXAC9IVRw"}),
    ("GET", f"/api/sources/{uuid.UUID(int=1)}", None),
    ("DELETE", f"/api/sources/{uuid.UUID(int=1)}", None),
    ("GET", "/api/vocabulary", None),
    ("POST", "/api/vocabulary", {"word": "hello"}),
    ("DELETE", f"/api/vocabulary/{uuid.UUID(int=1)}", None),
    ("POST", f"/api/vocabulary/{uuid.UUID(int=1)}/review", {"result": "known"}),
    ("GET", "/api/dictionary?word=hello", None),
    ("GET", f"/api/sources/{uuid.UUID(int=1)}/katakana", None),
    ("POST", f"/api/sources/{uuid.UUID(int=1)}/katakana", {"cue_ids": [str(uuid.UUID(int=2))]}),
    ("GET", f"/api/sources/{uuid.UUID(int=1)}/translations", None),
    ("POST", f"/api/sources/{uuid.UUID(int=1)}/translations", {"cue_ids": [str(uuid.UUID(int=2))]}),
    ("GET", "/api/ai/usage", None),
    ("GET", "/api/profile", None),
    ("PUT", "/api/profile", {"display_name": "山田"}),
    ("PUT", "/api/profile/avatar", {"animal": "cat", "accessory": None}),
]


def _call(client: TestClient, method: str, path: str, body: object, headers: dict[str, str] | None = None):
    return client.request(method, path, json=body, headers=headers)


def _assert_unauthorized(response) -> None:
    assert response.status_code == 401
    assert response.json() == {
        "error": {"code": "UNAUTHORIZED", "message": "ログインしてください。", "details": {}}
    }


def _source_with_cue(db_session: Session, owner: User, title: str) -> Source:
    source = Source(user_id=owner.id, source_type="file", title=title, original_filename=title)
    source.cues = [SubtitleCue(cue_index=0, start_ms=0, end_ms=1000, text="Hello there.")]
    db_session.add(source)
    db_session.commit()
    return source


# 通行証が無い・正しくない → 401


@pytest.mark.parametrize(("method", "path", "body"), PROTECTED)
def test_protected_api_without_token_is_unauthorized(anon_client: TestClient, method: str, path: str, body: object) -> None:
    _assert_unauthorized(_call(anon_client, method, path, body))


def test_file_import_without_token_is_unauthorized(anon_client: TestClient) -> None:
    response = anon_client.post("/api/sources/files", files={"file": ("a.srt", b"1\n00:00:01,000 --> 00:00:02,000\nHi\n")})

    _assert_unauthorized(response)


@pytest.mark.parametrize(
    "header",
    ["", "Bearer", "Bearer ", "Token abc", "Basic dXNlcjpwYXNz", "abc.def.ghi"],
)
def test_malformed_authorization_header_is_unauthorized(anon_client: TestClient, header: str) -> None:
    _assert_unauthorized(anon_client.get("/api/vocabulary", headers={"Authorization": header}))


def test_valid_token_with_other_scheme_is_unauthorized(anon_client: TestClient) -> None:
    # 本物の通行証でも、Bearer 以外の書き方では受け付けない。
    _assert_unauthorized(anon_client.get("/api/vocabulary", headers={"Authorization": f"Token {make_token()}"}))


def test_bearer_scheme_is_case_insensitive(anon_client: TestClient, user: User) -> None:
    response = anon_client.get("/api/vocabulary", headers={"Authorization": f"bearer {make_token()}"})

    assert response.status_code == 200


def test_tampered_token_is_unauthorized(anon_client: TestClient) -> None:
    # 署名はそのままで、中身（sub）だけを別の人に書き換える。
    header, _payload, signature = make_token(USER_A_SUB).split(".")
    _h, forged_payload, _s = make_token(USER_B_SUB).split(".")
    forged = ".".join([header, forged_payload, signature])

    _assert_unauthorized(anon_client.get("/api/vocabulary", headers=auth_header(forged)))


def test_token_signed_by_other_key_is_unauthorized(anon_client: TestClient) -> None:
    token = make_token(key=Ed25519PrivateKey.generate())

    _assert_unauthorized(anon_client.get("/api/vocabulary", headers=auth_header(token)))


def test_expired_token_is_unauthorized(anon_client: TestClient) -> None:
    token = make_token(expires_in=-60)

    _assert_unauthorized(anon_client.get("/api/vocabulary", headers=auth_header(token)))


@pytest.mark.parametrize(
    "claims",
    [
        # 発行元・宛先が別の Neon Auth
        {"iss": "https://other.test.invalid"},
        {"aud": "https://other.test.invalid"},
        # パスまで含めた URL は origin と一致しない
        {"iss": TEST_AUTH_BASE_URL, "aud": TEST_AUTH_BASE_URL},
        # 利用者がわからない
        {"sub": ""},
    ],
)
def test_wrong_claims_are_unauthorized(anon_client: TestClient, claims: dict[str, object]) -> None:
    token = make_token(**claims)

    _assert_unauthorized(anon_client.get("/api/vocabulary", headers=auth_header(token)))


def test_token_without_exp_is_unauthorized(anon_client: TestClient) -> None:
    payload = jwt.decode(make_token(), options={"verify_signature": False})
    del payload["exp"]
    token = jwt.encode(payload, TEST_PRIVATE_KEY, algorithm="EdDSA")

    _assert_unauthorized(anon_client.get("/api/vocabulary", headers=auth_header(token)))


def test_token_with_other_algorithm_is_unauthorized(anon_client: TestClient) -> None:
    # EdDSA 以外（共有鍵の HS256 など）は受け付けない。
    payload = jwt.decode(make_token(), options={"verify_signature": False})
    token = jwt.encode(payload, "shared-secret-that-is-long-enough-32b", algorithm="HS256")

    _assert_unauthorized(anon_client.get("/api/vocabulary", headers=auth_header(token)))


def test_unreachable_jwks_is_unauthorized(anon_client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def unreachable(_token: str) -> object:
        raise jwt.PyJWKClientConnectionError("down")

    monkeypatch.setattr(auth, "signing_key_for", unreachable)

    _assert_unauthorized(anon_client.get("/api/vocabulary", headers=auth_header(make_token())))


def test_missing_auth_base_url_is_unauthorized(anon_client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        auth,
        "get_settings",
        lambda: Settings(database_url="postgresql+psycopg://x/y", neon_auth_base_url="", app_env="local"),
    )

    _assert_unauthorized(anon_client.get("/api/vocabulary", headers=auth_header(make_token())))


def test_health_does_not_need_token(anon_client: TestClient) -> None:
    response = anon_client.get("/api/health")

    assert response.status_code == 200


# 公開鍵（JWKS）の読み取り


def test_signing_key_is_read_from_jwks(monkeypatch: pytest.MonkeyPatch) -> None:
    # Neon Auth の JWKS と同じ形（OKP / Ed25519）を返させ、kid が合う鍵で確かめられることを見る。
    jwk = jwt.algorithms.OKPAlgorithm.to_jwk(TEST_PRIVATE_KEY.public_key(), as_dict=True)
    jwk.update({"kid": "test-key", "alg": "EdDSA", "use": "sig"})
    requested: list[str] = []

    def fetch_data(self: jwt.PyJWKClient) -> dict[str, object]:
        requested.append(self.uri)
        return {"keys": [jwk]}

    monkeypatch.setattr(jwt.PyJWKClient, "fetch_data", fetch_data)
    auth._jwk_client.cache_clear()
    monkeypatch.setattr(auth, "signing_key_for", real_signing_key_for)

    claims = auth.verify_token(make_token())

    assert claims.auth_user_id == USER_A_SUB
    assert requested == [f"{TEST_AUTH_BASE_URL}/.well-known/jwks.json"]
    auth._jwk_client.cache_clear()


# 利用者とのひもづけ


def test_first_request_creates_user_and_reuses_it(anon_client: TestClient, db_session: Session) -> None:
    token = make_token("auth-user-new", email="new@example.com", name="New")

    first = anon_client.get("/api/vocabulary", headers=auth_header(token))
    # 本番ではリクエストの終わりにセッションを閉じ、確定していない書き込みは消える。テストでも同じにする。
    db_session.rollback()
    second = anon_client.get("/api/vocabulary", headers=auth_header(token))
    db_session.rollback()

    assert first.status_code == 200 and second.status_code == 200
    users = db_session.scalars(select(User).where(User.auth_user_id == "auth-user-new")).all()
    assert len(users) == 1
    assert users[0].email == "new@example.com"
    assert users[0].name == "New"


def test_user_email_follows_token(anon_client: TestClient, db_session: Session, user: User) -> None:
    anon_client.get("/api/vocabulary", headers=auth_header(make_token(USER_A_SUB, email="changed@example.com")))
    db_session.rollback()

    db_session.refresh(user)
    assert user.email == "changed@example.com"


def test_users_table_has_no_password_column() -> None:
    assert not [name for name in User.__table__.columns.keys() if "pass" in name.lower()]


# 他人のデータは見えない（404）


def test_sources_of_other_user_are_hidden(
    client: TestClient, db_session: Session, user: User, other_user: User
) -> None:
    mine = _source_with_cue(db_session, user, "mine.srt")
    theirs = _source_with_cue(db_session, other_user, "theirs.srt")

    listed = client.get("/api/sources").json()["items"]
    detail = client.get(f"/api/sources/{theirs.id}")

    assert [item["id"] for item in listed] == [str(mine.id)]
    assert detail.status_code == 404
    assert detail.json()["error"]["code"] == "NOT_FOUND"
    assert client.get(f"/api/sources/{mine.id}").status_code == 200


def test_imported_source_belongs_to_importer(client: TestClient, anon_client: TestClient, db_session: Session) -> None:
    created = client.post("/api/sources", json={"title": "私の動画"}).json()

    other = anon_client.get("/api/sources", headers=auth_header(make_token(USER_B_SUB)))

    assert db_session.get(Source, uuid.UUID(created["id"])).user_id is not None
    assert other.json() == {"items": []}


def test_vocabulary_of_other_user_is_hidden(
    client: TestClient, db_session: Session, other_user: User
) -> None:
    theirs = VocabularyItem(user_id=other_user.id, word="secret")
    db_session.add(theirs)
    db_session.commit()

    listed = client.get("/api/vocabulary").json()
    deleted = client.delete(f"/api/vocabulary/{theirs.id}")
    reviewed = client.post(f"/api/vocabulary/{theirs.id}/review", json={"result": "known"})

    assert listed == {"items": []}
    assert deleted.status_code == 404
    assert deleted.json()["error"]["code"] == "NOT_FOUND"
    assert reviewed.status_code == 404
    assert reviewed.json()["error"]["code"] == "NOT_FOUND"
    # 消されていない。復習の答えも書き換わっていない
    db_session.refresh(theirs)
    assert theirs.review_status == "unknown"
    assert theirs.last_reviewed_at is None


def test_cannot_save_with_other_users_cue(client: TestClient, db_session: Session, other_user: User) -> None:
    theirs = _source_with_cue(db_session, other_user, "theirs.srt")

    by_cue = client.post("/api/vocabulary", json={"word": "hello", "cue_id": str(theirs.cues[0].id)})
    by_source = client.post("/api/vocabulary", json={"word": "hello", "source_id": str(theirs.id)})

    # 無いときと同じ答えにして、他人のソースがあるかを漏らさない。
    assert by_cue.status_code == 400
    assert by_cue.json()["error"]["message"] == "出典のセリフが見つかりません。"
    assert by_source.status_code == 400
    assert by_source.json()["error"]["message"] == "出典の動画が見つかりません。"


def test_own_vocabulary_can_be_saved_listed_and_deleted(client: TestClient, db_session: Session, user: User) -> None:
    source = _source_with_cue(db_session, user, "mine.srt")

    saved = client.post("/api/vocabulary", json={"word": "Hello", "cue_id": str(source.cues[0].id)})
    listed = client.get("/api/vocabulary").json()["items"]
    deleted = client.delete(f"/api/vocabulary/{saved.json()['id']}")

    assert saved.status_code == 201
    assert [item["word"] for item in listed] == ["hello"]
    assert deleted.status_code == 200
    assert client.get("/api/vocabulary").json() == {"items": []}


def test_same_word_and_cue_can_be_saved_by_each_user(
    db_session: Session, user: User, other_user: User
) -> None:
    # 二重保存の判定は人ごと。
    source = _source_with_cue(db_session, user, "shared.srt")
    cue_id = source.cues[0].id
    db_session.add_all(
        [
            VocabularyItem(user_id=user.id, word="hello", cue_id=cue_id),
            VocabularyItem(user_id=other_user.id, word="hello", cue_id=cue_id),
        ]
    )
    db_session.commit()

    assert len(db_session.scalars(select(VocabularyItem)).all()) == 2


# 起動時の設定の確認


@pytest.mark.parametrize("app_env", ["stg", "prod"])
def test_public_env_without_auth_url_refuses_to_start(app_env: str) -> None:
    with pytest.raises(ValidationError, match="NEON_AUTH_BASE_URL"):
        Settings(database_url="postgresql+psycopg://x/y", app_env=app_env, neon_auth_base_url="")


@pytest.mark.parametrize("app_env", ["local", "test"])
def test_local_env_can_start_without_auth_url(app_env: str) -> None:
    settings = Settings(database_url="postgresql+psycopg://x/y", app_env=app_env, neon_auth_base_url="")

    assert settings.app_env == app_env


def test_unknown_app_env_refuses_to_start() -> None:
    with pytest.raises(ValidationError):
        Settings(database_url="postgresql+psycopg://x/y", app_env="production", neon_auth_base_url="https://a.invalid")
