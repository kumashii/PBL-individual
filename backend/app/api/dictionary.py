from dataclasses import asdict

from fastapi import APIRouter, Depends, Query

from app.api.deps import current_user
from app.api.errors import ApiError
from app.schemas import DictionaryEntryRead
from app.services import dictionary

router = APIRouter()

# 整形の前の長さの上限。整形後の上限（64文字）は services で確かめる。前後の記号の分だけ余裕を持たせる。
RAW_WORD_MAX_LENGTH = 100


# ログイン必須。ログインなしで使えると、外部の辞書 API へのただ乗りの窓口になるため（issue #37）。
# 利用者ごとのデータは無いので、利用者は確かめるだけで使わない。
@router.get("/dictionary", response_model=DictionaryEntryRead, dependencies=[Depends(current_user)])
def get_word(word: str = Query(max_length=RAW_WORD_MAX_LENGTH)) -> DictionaryEntryRead:
    try:
        normalized = dictionary.normalize_word(word)
    except dictionary.InvalidWord as exc:
        raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc

    try:
        entry = dictionary.lookup(normalized)
    except dictionary.WordNotFound as exc:
        raise ApiError(
            404,
            "WORD_NOT_FOUND",
            f"「{normalized}」の意味は辞書に見つかりませんでした。",
        ) from exc
    except dictionary.DictionaryUnavailable as exc:
        raise ApiError(
            502,
            "EXTERNAL_API_ERROR",
            "辞書のサービスにつながりませんでした。時間をおいて、もう一度試してください。",
        ) from exc

    return DictionaryEntryRead.model_validate(asdict(entry))
