"""ログインの通行証（Neon Auth の JWT）を確かめ、アプリの利用者（users）とひもづける（issue #37）。

- パスワードはアプリで持たない。ログインと通行証の発行は Neon Auth に任せる
- 通行証は EdDSA（Ed25519）で署名されている。公開鍵は <NEON_AUTH_BASE_URL>/.well-known/jwks.json から取り、
  プロセスの中でキャッシュする（PyJWKClient）。鍵の入れ替えで知らない kid が来たら、取り直す
- iss と aud は Auth URL の origin（パスを除いた部分）。期限（exp）は 15 分
"""

import logging
import urllib.parse
from dataclasses import dataclass
from functools import lru_cache

import jwt
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import User

logger = logging.getLogger("auth")

ALGORITHMS = ["EdDSA"]
# 公開鍵を取りに行くときの待ち時間（秒）。ログインの確認で利用者を長く待たせない。
JWKS_TIMEOUT_SECONDS = 5
# 公開鍵をキャッシュする時間（秒）。鍵が入れ替わっても、知らない kid が来れば取り直す。
JWKS_CACHE_SECONDS = 60 * 60
EMAIL_MAX_LENGTH = 320
NAME_MAX_LENGTH = 200


class InvalidToken(Exception):
    """通行証が無い・形が違う・改ざん・期限切れ・発行元が違う・鍵を取れない。どれも利用者には 401 で返す。"""


@dataclass(frozen=True)
class AuthClaims:
    auth_user_id: str
    email: str | None
    name: str | None


def verify_token(token: str) -> AuthClaims:
    """JWT を確かめ、利用者を表す値を取り出す。"""
    origin = _auth_origin()
    if origin is None:
        # Auth URL が設定されていない（手元で未設定など）。誰の通行証も確かめられない。
        raise InvalidToken("NEON_AUTH_BASE_URL is not set")
    try:
        signing_key = signing_key_for(token)
        claims = jwt.decode(
            token,
            key=signing_key,
            algorithms=ALGORITHMS,
            issuer=origin,
            audience=origin,
            options={"require": ["exp", "iss", "aud", "sub"]},
        )
    except jwt.PyJWTError as exc:
        raise InvalidToken(type(exc).__name__) from exc

    sub = claims.get("sub")
    if not isinstance(sub, str) or not sub.strip():
        raise InvalidToken("sub is empty")
    return AuthClaims(
        auth_user_id=sub,
        email=_short_text(claims.get("email"), EMAIL_MAX_LENGTH),
        name=_short_text(claims.get("name"), NAME_MAX_LENGTH),
    )


def signing_key_for(token: str) -> object:
    """通行証の kid に合う公開鍵を返す。テストではこの関数を差し替え、テスト用の鍵を使う。"""
    try:
        return _jwk_client(_jwks_url()).get_signing_key_from_jwt(token).key
    except jwt.PyJWKClientConnectionError as exc:
        # Neon Auth に届かないときも、利用者には 401 で返す（issue #37）。原因はログで追えるようにする。
        logger.error("jwks unavailable: error=%s", type(exc).__name__)
        raise


def get_or_create_user(session: Session, claims: AuthClaims) -> User:
    """sub に対応する利用者を返す。初めての人なら作る。commit はしない（入口が確定する）。"""
    user = _find_user(session, claims.auth_user_id)
    if user is None:
        user = User(auth_user_id=claims.auth_user_id, email=claims.email, name=claims.name)
        try:
            # 同じ人の最初のリクエストがほぼ同時に 2 つ届くと、一意制約で弾かれる。
            # そのときは自分の書き込みだけを取り消し、先に作られた行を使う。
            with session.begin_nested():
                session.add(user)
                session.flush()
        except IntegrityError:
            user = _find_user(session, claims.auth_user_id)
            if user is None:
                raise
        else:
            logger.info("user created: id=%s", user.id)
            return user

    # 表示用の値は Neon Auth の側が正。変わっていたら合わせる。
    if claims.email is not None and user.email != claims.email:
        user.email = claims.email
    if claims.name is not None and user.name != claims.name:
        user.name = claims.name
    return user


def _find_user(session: Session, auth_user_id: str) -> User | None:
    return session.scalars(select(User).where(User.auth_user_id == auth_user_id)).first()


def _auth_origin() -> str | None:
    base = get_settings().neon_auth_base_url.strip()
    if not base:
        return None
    parsed = urllib.parse.urlsplit(base)
    return f"{parsed.scheme}://{parsed.netloc}"


def _jwks_url() -> str:
    return f"{get_settings().neon_auth_base_url.strip().rstrip('/')}/.well-known/jwks.json"


@lru_cache(maxsize=1)
def _jwk_client(url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(url, cache_keys=True, lifespan=JWKS_CACHE_SECONDS, timeout=JWKS_TIMEOUT_SECONDS)


def _short_text(value: object, max_length: int) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    return value.strip()[:max_length]
