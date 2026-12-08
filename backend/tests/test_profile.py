"""プロフィール API（GET / PUT /api/profile）と、学習の記録の数え方のテスト（issue #76）。"""

from datetime import date, datetime, timedelta, timezone

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User, VocabularyItem
from app.services import profile
from tests.conftest import USER_A_SUB, USER_B_SUB, auth_header, make_token

JST = timezone(timedelta(hours=9))


def _add_item(
    db_session: Session,
    user: User,
    word: str,
    *,
    status: str = "unknown",
    created_at: datetime | None = None,
) -> VocabularyItem:
    item = VocabularyItem(user_id=user.id, word=word, review_status=status)
    if status != "unknown":
        item.last_reviewed_at = datetime.now(timezone.utc)
    if created_at is not None:
        # 1 つのテストの中では now() が同じ時刻を返すので、週を分けたい行は時刻を直接入れる。
        item.created_at = created_at
    db_session.add(item)
    db_session.commit()
    return item


# GET /api/profile


def test_get_profile_without_name_and_words(client: TestClient) -> None:
    response = client.get("/api/profile")

    assert response.status_code == 200
    body = response.json()
    assert body["email"] == f"{USER_A_SUB}@example.com"
    assert body["display_name"] is None
    stats = body["stats"]
    assert stats["vocabulary_count"] == 0
    assert stats["reviewed_count"] == 0
    assert stats["known_count"] == 0
    assert stats["learning_count"] == 0
    assert stats["unreviewed_count"] == 0
    # 0 件でも 8 週ぶんを返す。画面のグラフの形を崩さないため。
    assert len(stats["weeks"]) == 8
    assert all(week["saved"] == 0 and week["total"] == 0 for week in stats["weeks"])


def test_get_profile_counts_reviewed_words(client: TestClient, db_session: Session, user: User) -> None:
    _add_item(db_session, user, "apple", status="known")
    _add_item(db_session, user, "banana", status="known")
    _add_item(db_session, user, "cherry", status="learning")
    _add_item(db_session, user, "durian")

    stats = client.get("/api/profile").json()["stats"]

    assert stats["vocabulary_count"] == 4
    assert stats["reviewed_count"] == 3
    assert stats["known_count"] == 2
    assert stats["learning_count"] == 1
    assert stats["unreviewed_count"] == 1
    assert stats["weeks"][-1]["saved"] == 4
    assert stats["weeks"][-1]["total"] == 4


def test_get_profile_does_not_count_other_users_words(
    client: TestClient, db_session: Session, user: User, other_user: User
) -> None:
    _add_item(db_session, user, "apple", status="known")
    _add_item(db_session, other_user, "banana", status="known")
    _add_item(db_session, other_user, "cherry", status="learning")
    other_user.display_name = "べつの人"
    db_session.commit()

    body = client.get("/api/profile").json()

    assert body["display_name"] is None
    assert body["stats"]["vocabulary_count"] == 1
    assert body["stats"]["reviewed_count"] == 1


def test_get_profile_requires_login(anon_client: TestClient) -> None:
    response = anon_client.get("/api/profile")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


def test_get_profile_rejects_tampered_token(anon_client: TestClient) -> None:
    token = make_token(USER_A_SUB, key=Ed25519PrivateKey.generate())

    response = anon_client.get("/api/profile", headers=auth_header(token))

    assert response.status_code == 401


# PUT /api/profile


def test_update_profile_saves_display_name(client: TestClient, db_session: Session, user: User) -> None:
    response = client.put("/api/profile", json={"display_name": "  山田 太郎  "})

    assert response.status_code == 200
    assert response.json()["display_name"] == "山田 太郎"
    db_session.refresh(user)
    assert user.display_name == "山田 太郎"
    # 読み直しても残っている。
    assert client.get("/api/profile").json()["display_name"] == "山田 太郎"


def test_update_profile_accepts_max_length(client: TestClient) -> None:
    name = "あ" * profile.DISPLAY_NAME_MAX_LENGTH

    response = client.put("/api/profile", json={"display_name": name})

    assert response.status_code == 200
    assert response.json()["display_name"] == name


@pytest.mark.parametrize(
    ("value", "message"),
    [
        ("", "名前を入力してください。"),
        ("   ", "名前を入力してください。"),
        ("あ" * 21, "名前は 20 文字以内にしてください。"),
        ("山田\n太郎", "名前に使えない文字が含まれています。"),
    ],
)
def test_update_profile_rejects_invalid_name(
    client: TestClient, db_session: Session, user: User, value: str, message: str
) -> None:
    response = client.put("/api/profile", json={"display_name": value})

    assert response.status_code == 400
    assert response.json()["error"] == {"code": "INVALID_REQUEST", "message": message, "details": {}}
    db_session.refresh(user)
    assert user.display_name is None


def test_update_profile_rejects_unknown_field(client: TestClient) -> None:
    response = client.put("/api/profile", json={"display_name": "山田", "email": "x@example.com"})

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_REQUEST"


def test_update_profile_changes_only_own_name(
    client: TestClient, db_session: Session, user: User, other_user: User
) -> None:
    client.put("/api/profile", json={"display_name": "山田"})

    db_session.refresh(other_user)
    assert other_user.display_name is None
    other_client_body = client.get("/api/profile", headers=auth_header(make_token(USER_B_SUB))).json()
    assert other_client_body["display_name"] is None
    assert other_client_body["email"] == f"{USER_B_SUB}@example.com"


def test_update_profile_requires_login(anon_client: TestClient) -> None:
    response = anon_client.put("/api/profile", json={"display_name": "山田"})

    assert response.status_code == 401


def test_login_does_not_overwrite_display_name(client: TestClient, db_session: Session, user: User) -> None:
    client.put("/api/profile", json={"display_name": "山田"})

    # Neon Auth の名前が変わっても、本人が決めた表示名はそのまま。
    client.get("/api/profile", headers=auth_header(make_token(USER_A_SUB, name="Neon の名前")))

    db_session.refresh(user)
    assert user.name == "Neon の名前"
    assert user.display_name == "山田"


# 週ごとの数え方（services）


def test_weeks_are_split_on_monday_in_japan_time(db_session: Session, user: User) -> None:
    # 2026-12-08 は火曜日。今週の月曜日は 12-07。
    today = date(2026, 12, 8)
    # 日曜の 23:30（日本時間）は前の週、月曜の 0:30 は今週。UTC で区切ると、どちらも前の週になってしまう。
    _add_item(db_session, user, "sunday", created_at=datetime(2026, 12, 6, 23, 30, tzinfo=JST))
    _add_item(db_session, user, "monday", created_at=datetime(2026, 12, 7, 0, 30, tzinfo=JST))

    stats = profile.get_stats(db_session, user.id, today)

    assert [week.week_start for week in stats.weeks][-2:] == [date(2026, 11, 30), date(2026, 12, 7)]
    assert stats.weeks[0].week_start == date(2026, 10, 19)
    assert (stats.weeks[-2].saved, stats.weeks[-2].total) == (1, 1)
    assert (stats.weeks[-1].saved, stats.weeks[-1].total) == (1, 2)


def test_words_older_than_shown_weeks_count_in_total(db_session: Session, user: User) -> None:
    today = date(2026, 12, 8)
    _add_item(db_session, user, "old", created_at=datetime(2026, 9, 1, 12, 0, tzinfo=JST))
    _add_item(db_session, user, "new", created_at=datetime(2026, 12, 8, 12, 0, tzinfo=JST))

    stats = profile.get_stats(db_session, user.id, today)

    assert sum(week.saved for week in stats.weeks) == 1
    assert stats.weeks[0].total == 1
    assert stats.weeks[-1].total == 2
    assert stats.vocabulary_count == 2


@pytest.mark.parametrize("value", ["山田", "  Taro  ", "a" * 20])
def test_normalize_display_name_accepts(value: str) -> None:
    assert profile.normalize_display_name(value) == value.strip()


# PUT /api/profile/avatar（issue #80）


def _add_known_words(db_session: Session, user: User, count: int) -> None:
    for index in range(count):
        _add_item(db_session, user, f"word{index}", status="known")


def test_get_profile_without_avatar(client: TestClient) -> None:
    body = client.get("/api/profile").json()

    assert body["avatar"] == {"animal": None, "accessory": None}
    accessories = {item["key"]: item for item in body["accessories"]}
    assert list(accessories) == ["ribbon", "glasses", "headphones", "beret", "scarf", "crown"]
    assert accessories["ribbon"] == {"key": "ribbon", "unlocked": True, "requirement_kind": None, "requirement_count": 0}
    assert accessories["glasses"]["unlocked"] is False
    assert accessories["glasses"]["requirement_kind"] == "vocabulary"
    assert accessories["crown"]["requirement_count"] == 500


def test_update_avatar_saves_animal_and_accessory(client: TestClient, db_session: Session, user: User) -> None:
    response = client.put("/api/profile/avatar", json={"animal": "cat", "accessory": "ribbon"})

    assert response.status_code == 200
    assert response.json()["avatar"] == {"animal": "cat", "accessory": "ribbon"}
    db_session.refresh(user)
    assert (user.avatar_animal, user.avatar_accessory) == ("cat", "ribbon")
    # 読み直しても残っている。
    assert client.get("/api/profile").json()["avatar"] == {"animal": "cat", "accessory": "ribbon"}


def test_update_avatar_can_reset_to_initial(client: TestClient, db_session: Session, user: User) -> None:
    client.put("/api/profile/avatar", json={"animal": "cat", "accessory": "ribbon"})

    response = client.put("/api/profile/avatar", json={"animal": None, "accessory": None})

    assert response.status_code == 200
    assert response.json()["avatar"] == {"animal": None, "accessory": None}


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ({"animal": "dragon", "accessory": None}, "用意していない動物です。"),
        ({"animal": "cat", "accessory": "cape"}, "用意していない小物です。"),
        ({"animal": "cat", "accessory": "crown"}, "この小物はまだ使えません。"),
    ],
)
def test_update_avatar_rejects_invalid_values(
    client: TestClient, db_session: Session, user: User, body: dict[str, object], message: str
) -> None:
    response = client.put("/api/profile/avatar", json=body)

    assert response.status_code == 400
    assert response.json()["error"] == {"code": "INVALID_REQUEST", "message": message, "details": {}}
    db_session.refresh(user)
    assert user.avatar_animal is None and user.avatar_accessory is None


def test_update_avatar_rejects_unknown_field(client: TestClient) -> None:
    response = client.put("/api/profile/avatar", json={"animal": "cat", "accessory": None, "color": "red"})

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_REQUEST"


def test_update_avatar_requires_both_fields(client: TestClient, db_session: Session, user: User) -> None:
    client.put("/api/profile/avatar", json={"animal": "cat", "accessory": "ribbon"})

    # 小物を送らないと、保存済みの小物を黙って消さずに断る。
    response = client.put("/api/profile/avatar", json={"animal": "dog"})

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_REQUEST"
    db_session.refresh(user)
    assert (user.avatar_animal, user.avatar_accessory) == ("cat", "ribbon")


def test_glasses_unlock_at_thirty_words(client: TestClient, db_session: Session, user: User) -> None:
    for index in range(29):
        _add_item(db_session, user, f"word{index}")
    response = client.put("/api/profile/avatar", json={"animal": "owl", "accessory": "glasses"})
    assert response.status_code == 400

    _add_item(db_session, user, "word29")
    response = client.put("/api/profile/avatar", json={"animal": "owl", "accessory": "glasses"})

    assert response.status_code == 200
    assert response.json()["avatar"] == {"animal": "owl", "accessory": "glasses"}


def test_update_avatar_unlocks_accessory_by_known_words(client: TestClient, db_session: Session, user: User) -> None:
    _add_known_words(db_session, user, 49)
    assert client.put("/api/profile/avatar", json={"animal": "bear", "accessory": "headphones"}).status_code == 400

    _add_item(db_session, user, "word49", status="known")
    response = client.put("/api/profile/avatar", json={"animal": "bear", "accessory": "headphones"})

    assert response.status_code == 200
    assert response.json()["avatar"]["accessory"] == "headphones"
    unlocked = {item["key"]: item["unlocked"] for item in response.json()["accessories"]}
    assert unlocked["headphones"] is True and unlocked["beret"] is False


def test_accessory_is_hidden_when_condition_is_no_longer_met(
    client: TestClient, db_session: Session, user: User
) -> None:
    _add_known_words(db_session, user, 50)
    client.put("/api/profile/avatar", json={"animal": "bear", "accessory": "headphones"})

    # 復習で「まだ」と答え直して、覚えた数が 50 を下回る。
    item = db_session.scalars(select(VocabularyItem).where(VocabularyItem.user_id == user.id)).first()
    item.review_status = "learning"
    db_session.commit()

    body = client.get("/api/profile").json()
    assert body["avatar"] == {"animal": "bear", "accessory": None}


def test_update_avatar_changes_only_own_avatar(
    client: TestClient, db_session: Session, user: User, other_user: User
) -> None:
    client.put("/api/profile/avatar", json={"animal": "cat", "accessory": None})

    db_session.refresh(other_user)
    assert other_user.avatar_animal is None
    other_body = client.get("/api/profile", headers=auth_header(make_token(USER_B_SUB))).json()
    assert other_body["avatar"] == {"animal": None, "accessory": None}


def test_update_avatar_requires_login(anon_client: TestClient) -> None:
    response = anon_client.put("/api/profile/avatar", json={"animal": "cat", "accessory": None})

    assert response.status_code == 401
