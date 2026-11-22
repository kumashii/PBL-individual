"""API の入口で共通に使う依存（Depends）。"""

import logging

from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.api.errors import ApiError
from app.database import get_session
from app.models import User
from app.services import auth

logger = logging.getLogger("auth")

UNAUTHORIZED_MESSAGE = "ログインしてください。"


def current_user(
    authorization: str | None = Header(default=None),
    session: Session = Depends(get_session),
) -> User:
    """Authorization: Bearer <JWT> を確かめ、ログイン中の利用者を返す。

    通行証が無い・壊れている・期限切れ・改ざん・発行元違いは、どれも UNAUTHORIZED（401）。
    理由は利用者に見せず、ログにだけ残す（どこが違うかを外に教えないため）。
    初めての人は users に行を作り、メールや名前が変わっていれば直すので、ここで確定（commit）する。
    """
    token = _bearer_token(authorization)
    if token is None:
        raise ApiError(403, "UNAUTHORIZED", UNAUTHORIZED_MESSAGE)
    try:
        claims = auth.verify_token(token)
    except auth.InvalidToken as exc:
        logger.warning("unauthorized: reason=%s", exc)
        raise ApiError(401, "UNAUTHORIZED", UNAUTHORIZED_MESSAGE) from exc

    user = auth.get_or_create_user(session, claims)
    # 条件を付けずに確定する。新しい行は begin_nested の中で flush 済みで、session.new に残らない。
    # 「session.new か dirty のときだけ」にすると、読むだけの API では行が毎回取り消されていた（手元の検証で発見）。
    session.commit()
    return user


def _bearer_token(authorization: str | None) -> str | None:
    if authorization is None:
        return None
    scheme, _, token = authorization.strip().partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return None
    return token.strip()
