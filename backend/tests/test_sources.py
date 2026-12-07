import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Source, SubtitleCue, User, VocabularyItem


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


# DELETE /api/sources/{source_id}（issue #40。E2E で取り込んだ字幕を片付けるため）


def _source_with_cue_and_word(db_session: Session, owner: User) -> tuple[Source, VocabularyItem]:
    source = Source(user_id=owner.id, source_type="file", title="e2e.srt", original_filename="e2e.srt")
    source.cues = [SubtitleCue(cue_index=0, start_ms=0, end_ms=1000, text="Hello there.")]
    db_session.add(source)
    db_session.flush()
    word = VocabularyItem(user_id=owner.id, word="hello", source_id=source.id, cue_id=source.cues[0].id)
    db_session.add(word)
    db_session.commit()
    return source, word


def test_delete_source_removes_source_and_cues_but_keeps_vocabulary(
    client: TestClient,
    db_session: Session,
    user: User,
) -> None:
    source, word = _source_with_cue_and_word(db_session, user)
    source_id = source.id

    response = client.delete(f"/api/sources/{source_id}")

    assert response.status_code == 200
    assert response.json() == {"status": "deleted", "id": str(source_id)}
    db_session.expire_all()
    assert db_session.get(Source, source_id) is None
    assert db_session.scalar(select(func.count()).select_from(SubtitleCue).where(SubtitleCue.source_id == source_id)) == 0
    # 覚えた語は残し、出どころだけを空にする。
    kept = db_session.get(VocabularyItem, word.id)
    assert kept is not None
    assert kept.source_id is None
    assert kept.cue_id is None
    assert client.get(f"/api/sources/{source_id}").status_code == 404


def test_delete_source_not_found(client: TestClient) -> None:
    response = client.delete(f"/api/sources/{uuid.uuid4()}")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_delete_source_of_other_user_is_not_found_and_kept(
    client: TestClient,
    db_session: Session,
    other_user: User,
) -> None:
    theirs, _ = _source_with_cue_and_word(db_session, other_user)

    response = client.delete(f"/api/sources/{theirs.id}")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"
    db_session.expire_all()
    assert db_session.get(Source, theirs.id) is not None


def test_delete_source_rejects_malformed_id(client: TestClient) -> None:
    response = client.delete("/api/sources/abc")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_REQUEST"
