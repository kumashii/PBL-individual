import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Source, User


def count_sources(session: Session) -> int:
    return session.scalar(select(func.count()).select_from(Source))


# POST /api/sources


def test_create_source_strips_title_and_saves_it(
    client: TestClient,
    db_session: Session,
) -> None:
    response = client.post("/api/sources", json={"title": "  仮のタイトル  "})

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "仮のタイトル"
    assert body["source_type"] == "file"
    assert body["language"] == "en"
    assert body["youtube_video_id"] is None
    assert body["original_filename"] is None

    saved = db_session.get(Source, uuid.UUID(body["id"]))
    assert saved is not None
    assert saved.title == "仮のタイトル"


@pytest.mark.parametrize("title", ["", "   ", "\t\n "])
def test_create_source_rejects_blank_title(
    client: TestClient,
    db_session: Session,
    title: str,
) -> None:
    response = client.post("/api/sources", json={"title": title})

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_REQUEST"
    assert count_sources(db_session) == 0


def test_create_source_accepts_title_of_500_characters(client: TestClient) -> None:
    title = "a" * 500

    response = client.post("/api/sources", json={"title": title})

    assert response.status_code == 201
    assert response.json()["title"] == title


def test_create_source_rejects_title_of_501_characters(
    client: TestClient,
    db_session: Session,
) -> None:
    response = client.post("/api/sources", json={"title": "a" * 501})

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_REQUEST"
    assert count_sources(db_session) == 0


def test_create_source_length_is_checked_after_stripping(client: TestClient) -> None:
    response = client.post("/api/sources", json={"title": "  " + "a" * 500 + "  "})

    assert response.status_code == 201
    assert response.json()["title"] == "a" * 500


@pytest.mark.parametrize(
    "kwargs",
    [
        {"json": {}},
        {"content": b"{not json", "headers": {"Content-Type": "application/json"}},
    ],
    ids=["missing-title", "broken-json"],
)
def test_create_source_rejects_malformed_request(
    client: TestClient,
    kwargs: dict,
) -> None:
    response = client.post("/api/sources", **kwargs)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_REQUEST"


# GET /api/sources


def test_list_sources_returns_empty_items(client: TestClient) -> None:
    response = client.get("/api/sources")

    assert response.status_code == 200
    assert response.json() == {"items": []}


def test_list_sources_returns_newest_first(
    client: TestClient,
    db_session: Session,
    user: User,
) -> None:
    # テストは 1 つのトランザクションの中で動くため、DB の now() はどの行でも同じになる。
    # 並び順を確かめるため、created_at をわざとずらして直接入れる。入れる順番も混ぜる。
    base = datetime(2026, 11, 21, 10, 0, tzinfo=timezone.utc)
    for title, minutes in [("二件目", 1), ("一件目", 0), ("三件目", 2)]:
        db_session.add(
            Source(
                user_id=user.id,
                source_type="file",
                title=title,
                language="en",
                created_at=base + timedelta(minutes=minutes),
            )
        )
    db_session.flush()

    response = client.get("/api/sources")

    assert response.status_code == 200
    titles = [item["title"] for item in response.json()["items"]]
    assert titles == ["三件目", "二件目", "一件目"]


def test_list_sources_orders_same_created_at_by_id_desc(
    client: TestClient,
    db_session: Session,
    user: User,
) -> None:
    created_at = datetime(2026, 11, 21, 10, 0, tzinfo=timezone.utc)
    small_id = uuid.UUID("00000000-0000-0000-0000-000000000001")
    large_id = uuid.UUID("00000000-0000-0000-0000-000000000002")
    for source_id, title in [(small_id, "id が小さい"), (large_id, "id が大きい")]:
        db_session.add(
            Source(
                id=source_id,
                user_id=user.id,
                source_type="file",
                title=title,
                language="en",
                created_at=created_at,
            )
        )
    db_session.flush()

    response = client.get("/api/sources")

    assert response.status_code == 200
    ids = [item["id"] for item in response.json()["items"]]
    assert ids == [str(large_id), str(small_id)]
