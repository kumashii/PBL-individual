import logging
from datetime import date, datetime

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.api.errors import ApiError
from app.database import get_session
from app.models import User
from app.schemas import AvatarUpdate, ProfileRead, ProfileUpdate
from app.services import profile

router = APIRouter()
logger = logging.getLogger("profile")


def _today() -> date:
    return datetime.now(profile.JST).date()


def _read(session: Session, user: User) -> ProfileRead:
    stats = profile.get_stats(session, user.id, _today())
    return ProfileRead.model_validate(
        {
            "email": user.email,
            "display_name": user.display_name,
            "avatar": {"animal": user.avatar_animal, "accessory": profile.effective_accessory(user, stats)},
            "accessories": profile.accessory_states(stats),
            "stats": stats,
        }
    )


@router.get("/profile", response_model=ProfileRead)
def get_profile(
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
) -> ProfileRead:
    # いつもログイン中の本人の分だけを返す。ID を受け取らないので、他人のプロフィールは指定できない。
    return _read(session, user)


@router.put("/profile", response_model=ProfileRead)
def update_profile(
    payload: ProfileUpdate,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
) -> ProfileRead:
    try:
        profile.update_display_name(session, user, payload.display_name)
    except profile.InvalidDisplayName as exc:
        raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc
    session.commit()
    logger.info("display name updated: user_id=%s", user.id)
    return _read(session, user)


@router.put("/profile/avatar", response_model=ProfileRead)
def update_avatar(
    payload: AvatarUpdate,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
) -> ProfileRead:
    try:
        profile.update_avatar(session, user, payload.animal, payload.accessory, _today())
    except profile.InvalidAvatar as exc:
        raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc
    session.commit()
    logger.info("avatar updated: user_id=%s animal=%s accessory=%s", user.id, payload.animal, payload.accessory)
    return _read(session, user)
