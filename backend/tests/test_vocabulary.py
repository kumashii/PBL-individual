"""単語帳 API（POST / GET / DELETE /api/vocabulary）と vocabulary_items 表のテスト。"""

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Source, SubtitleCue, User, VocabularyItem
from app.services import vocabulary


@pytest.fixture
def source_with_cues(db_session: Session, user: User) -> Source:
    source = Source(user_id=user.id, source_type="file", title="sample.srt", original_filename="sample.srt")
    source.cues = [
        SubtitleCue(cue_index=0, start_ms=1200, end_ms=3400, text="Hello, how are you?"),
        SubtitleCue(cue_index=1, start_ms=4000, end_ms=6500, text="Hello again."),
    ]
    db_session.add(source)
    db_session.commit()
    return source


def _payload(source: Source, cue_index: int = 0, **overrides: object) -> dict[str, object]:
    cue = source.cues[cue_index]
    body: dict[str, object] = {
        "word": "hello",
        "definition": "名詞: A greeting.",
        "pronunciation": "/həˈləʊ/",
        "source_sentence": cue.text,
        "source_id": str(source.id),
        "cue_id": str(cue.id),
    }
    body.update(overrides)
    return body


# POST /api/vocabulary


def test_create_vocabulary_item_saves_word_with_source(
    client: TestClient, db_session: Session, source_with_cues: Source
) -> None:
    response = client.post("/api/vocabulary", json=_payload(source_with_cues))

    assert response.status_code == 201
    body = response.json()
    assert body["word"] == "hello"
    assert body["definition"] == "名詞: A greeting."
    assert body["pronunciation"] == "/həˈləʊ/"
    assert body["source_sentence"] == "Hello, how are you?"
    assert body["source_id"] == str(source_with_cues.id)
    assert body["cue_id"] == str(source_with_cues.cues[0].id)
    assert body["created_at"]
    saved = db_session.get(VocabularyItem, uuid.UUID(body["id"]))
    assert saved is not None and saved.word == "hello"


def test_create_vocabulary_item_normalizes_word(client: TestClient, source_with_cues: Source) -> None:
    response = client.post("/api/vocabulary", json=_payload(source_with_cues, word=" Hello, "))

    assert response.status_code == 201
    assert response.json()["word"] == "hello"


def test_create_vocabulary_item_fills_source_from_cue(client: TestClient, source_with_cues: Source) -> None:
    response = client.post("/api/vocabulary", json=_payload(source_with_cues, source_id=None))

    assert response.status_code == 201
    assert response.json()["source_id"] == str(source_with_cues.id)


def test_create_vocabulary_item_without_definition_and_source(client: TestClient) -> None:
    # 辞書に無い単語（意味なし）や、出典なしでも保存できる（設計書 3.6）。空の文字列は NULL にする。
    response = client.post(
        "/api/vocabulary",
        json={"word": "I'm", "definition": "  ", "pronunciation": None},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["word"] == "i'm"
    assert body["definition"] is None
    assert body["source_id"] is None
    assert body["cue_id"] is None


def test_create_vocabulary_item_twice_returns_existing(
    client: TestClient, db_session: Session, source_with_cues: Source
) -> None:
    first = client.post("/api/vocabulary", json=_payload(source_with_cues))
    second = client.post("/api/vocabulary", json=_payload(source_with_cues, word="HELLO"))

    assert first.status_code == 201
    assert second.status_code == 200
    assert second.json()["id"] == first.json()["id"]
    assert len(db_session.scalars(select(VocabularyItem)).all()) == 1


def test_create_vocabulary_item_same_word_other_cue_is_saved(
    client: TestClient, source_with_cues: Source
) -> None:
    first = client.post("/api/vocabulary", json=_payload(source_with_cues, cue_index=0))
    second = client.post("/api/vocabulary", json=_payload(source_with_cues, cue_index=1))

    assert first.status_code == 201
    assert second.status_code == 201
    assert second.json()["id"] != first.json()["id"]


@pytest.mark.parametrize(
    "overrides",
    [
        {"word": ""},
        {"word": "123"},
        {"word": "x" * 201},
        {"definition": "x" * 5001},
        {"cue_id": "not-a-uuid"},
    ],
)
def test_create_vocabulary_item_rejects_invalid_input(
    client: TestClient, source_with_cues: Source, overrides: dict[str, object]
) -> None:
    response = client.post("/api/vocabulary", json=_payload(source_with_cues, **overrides))

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_REQUEST"


def test_create_vocabulary_item_rejects_unknown_cue(client: TestClient, source_with_cues: Source) -> None:
    response = client.post(
        "/api/vocabulary",
        json=_payload(source_with_cues, cue_id=str(uuid.uuid4())),
    )

    assert response.status_code == 400
    assert response.json()["error"]["message"] == "出典のセリフが見つかりません。"


def test_create_vocabulary_item_rejects_unknown_source(client: TestClient) -> None:
    response = client.post("/api/vocabulary", json={"word": "hello", "source_id": str(uuid.uuid4())})

    assert response.status_code == 400
    assert response.json()["error"]["message"] == "出典の動画が見つかりません。"


def test_create_vocabulary_item_rejects_cue_of_other_source(
    client: TestClient, db_session: Session, source_with_cues: Source, user: User
) -> None:
    other = Source(user_id=user.id, source_type="file", title="other.srt", original_filename="other.srt")
    db_session.add(other)
    db_session.commit()

    response = client.post("/api/vocabulary", json=_payload(source_with_cues, source_id=str(other.id)))

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_REQUEST"


# GET /api/vocabulary


def test_list_vocabulary_returns_empty_items(client: TestClient) -> None:
    response = client.get("/api/vocabulary")

    assert response.status_code == 200
    assert response.json() == {"items": []}


def test_list_vocabulary_returns_newest_first(client: TestClient, db_session: Session, user: User) -> None:
    # 1 つのトランザクションでは now() が同じになるので、保存日時をずらして直接入れる。入れる順番も混ぜる。
    base = datetime(2026, 11, 22, 10, 0, tzinfo=timezone.utc)
    for word, minutes in [("second", 1), ("third", 2), ("first", 0)]:
        db_session.add(VocabularyItem(user_id=user.id, word=word, created_at=base + timedelta(minutes=minutes)))
    db_session.commit()

    response = client.get("/api/vocabulary")

    assert [item["word"] for item in response.json()["items"]] == ["third", "second", "first"]


# DELETE /api/vocabulary/{item_id}


def test_delete_vocabulary_item(client: TestClient, db_session: Session, source_with_cues: Source) -> None:
    item_id = client.post("/api/vocabulary", json=_payload(source_with_cues)).json()["id"]

    response = client.delete(f"/api/vocabulary/{item_id}")

    assert response.status_code == 200
    assert response.json() == {"status": "deleted", "id": item_id}
    assert db_session.get(VocabularyItem, uuid.UUID(item_id)) is None
    assert client.get("/api/vocabulary").json() == {"items": []}


def test_delete_vocabulary_item_not_found(client: TestClient) -> None:
    response = client.delete(f"/api/vocabulary/{uuid.uuid4()}")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_delete_vocabulary_item_rejects_malformed_id(client: TestClient) -> None:
    response = client.delete("/api/vocabulary/abc")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_REQUEST"


# vocabulary_items 表の制約


def test_deleting_source_keeps_vocabulary_item(
    client: TestClient, db_session: Session, source_with_cues: Source
) -> None:
    item_id = uuid.UUID(client.post("/api/vocabulary", json=_payload(source_with_cues)).json()["id"])

    # ORM ではなく SQL で消し、DB の ON DELETE SET NULL を確かめる。
    db_session.execute(delete(Source).where(Source.id == source_with_cues.id))
    db_session.commit()
    db_session.expire_all()

    item = db_session.get(VocabularyItem, item_id)
    assert item is not None
    assert item.source_id is None
    assert item.cue_id is None
    assert item.source_sentence == "Hello, how are you?"


def test_unique_word_and_cue_is_enforced_by_database(
    db_session: Session, source_with_cues: Source, user: User
) -> None:
    cue_id = source_with_cues.cues[0].id
    db_session.add(VocabularyItem(user_id=user.id, word="hello", cue_id=cue_id))
    db_session.commit()

    db_session.add(VocabularyItem(user_id=user.id, word="hello", cue_id=cue_id))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_same_word_without_cue_can_be_saved_twice(db_session: Session, user: User) -> None:
    db_session.add_all([VocabularyItem(user_id=user.id, word="hello"), VocabularyItem(user_id=user.id, word="hello")])
    db_session.commit()

    assert len(db_session.scalars(select(VocabularyItem)).all()) == 2


# app.services.vocabulary（API を通さずに呼ぶ）


def _save(db_session: Session, source: Source, word: str = "hello") -> vocabulary.SaveResult:
    cue = source.cues[0]
    return vocabulary.save_item(
        db_session,
        user_id=source.user_id,
        word=word,
        definition="名詞: A greeting.",
        pronunciation=None,
        source_sentence=cue.text,
        source_id=None,
        cue_id=cue.id,
    )


def test_save_item_creates_without_commit(db_session: Session, source_with_cues: Source) -> None:
    result = _save(db_session, source_with_cues, word="Hello")

    assert result.created is True
    assert result.item.word == "hello"
    assert result.item.source_id == source_with_cues.id
    # commit は入口が行う。ここではまだ確定していないが、同じセッションからは見える。
    assert db_session.in_transaction()
    assert db_session.scalars(select(VocabularyItem)).one().id == result.item.id


def test_save_item_returns_existing_for_same_word_and_cue(
    db_session: Session, source_with_cues: Source
) -> None:
    first = _save(db_session, source_with_cues)
    second = _save(db_session, source_with_cues)

    assert second.created is False
    assert second.item.id == first.item.id


def test_save_item_returns_existing_when_unique_constraint_hits(
    db_session: Session, source_with_cues: Source, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = _save(db_session, source_with_cues)
    # ほぼ同時の 2 回目を再現する。最初の重複確認では「まだ無い」と答えさせ、一意制約で弾かせる。
    real_find_same = vocabulary._find_same
    calls: list[str] = []

    def find_same_first_misses(
        session: Session, user_id: uuid.UUID, word: str, cue_id: uuid.UUID | None
    ) -> VocabularyItem | None:
        calls.append(word)
        if len(calls) == 1:
            return None
        return real_find_same(session, user_id, word, cue_id)

    monkeypatch.setattr(vocabulary, "_find_same", find_same_first_misses)

    second = _save(db_session, source_with_cues)

    assert second.created is False
    assert second.item.id == first.item.id
    # 1 回目の確認で見逃し、一意制約で弾かれてから、もう一度確かめている。
    assert calls == ["hello", "hello"]
    # 弾かれた書き込みだけが取り消され、先に保存した 1 件は残っている。
    assert len(db_session.scalars(select(VocabularyItem)).all()) == 1


def test_save_item_rejects_invalid_word(db_session: Session, user: User) -> None:
    with pytest.raises(vocabulary.InvalidVocabularyInput):
        vocabulary.save_item(
            db_session,
            user_id=user.id,
            word="123",
            definition=None,
            pronunciation=None,
            source_sentence=None,
            source_id=None,
            cue_id=None,
        )


def test_delete_item_returns_false_when_missing(db_session: Session, user: User) -> None:
    assert vocabulary.delete_item(db_session, user.id, uuid.uuid4()) is False


# POST /api/vocabulary/{id}/review（復習カード、issue #45）


def test_new_vocabulary_item_is_not_reviewed_yet(client: TestClient, source_with_cues: Source) -> None:
    body = client.post("/api/vocabulary", json=_payload(source_with_cues)).json()

    assert body["review_status"] == "unknown"
    assert body["last_reviewed_at"] is None


@pytest.mark.parametrize("result", ["known", "learning"])
def test_review_vocabulary_item_records_result(
    client: TestClient, db_session: Session, source_with_cues: Source, result: str
) -> None:
    item_id = client.post("/api/vocabulary", json=_payload(source_with_cues)).json()["id"]

    response = client.post(f"/api/vocabulary/{item_id}/review", json={"result": result})

    # 本番ではリクエストの終わりにセッションを閉じ、確定していない書き込みは消える。次のリクエストより前に取り消して、
    # 確定した分だけが残ることを確かめる（テストでは次のリクエストのログイン確認が commit するため、その前に見る）。
    db_session.rollback()
    saved = db_session.get(VocabularyItem, uuid.UUID(item_id))
    assert saved is not None and saved.review_status == result

    assert response.status_code == 200
    assert response.json()["id"] == item_id
    assert response.json()["review_status"] == result
    assert response.json()["last_reviewed_at"]
    # 一覧にも出る。復習画面は、次に開いたとき一覧の値で「まだ」の単語から出す
    listed = client.get("/api/vocabulary").json()["items"][0]
    assert listed["review_status"] == result


def test_review_vocabulary_item_overwrites_previous_answer(client: TestClient, source_with_cues: Source) -> None:
    item_id = client.post("/api/vocabulary", json=_payload(source_with_cues)).json()["id"]
    first = client.post(f"/api/vocabulary/{item_id}/review", json={"result": "learning"}).json()

    second = client.post(f"/api/vocabulary/{item_id}/review", json={"result": "known"}).json()

    assert second["review_status"] == "known"
    assert second["last_reviewed_at"] >= first["last_reviewed_at"]


@pytest.mark.parametrize(
    "body",
    [{"result": "unknown"}, {"result": "remembered"}, {}, {"result": "known", "extra": 1}],
)
def test_review_vocabulary_item_rejects_invalid_result(
    client: TestClient, db_session: Session, source_with_cues: Source, body: dict[str, object]
) -> None:
    item_id = client.post("/api/vocabulary", json=_payload(source_with_cues)).json()["id"]

    response = client.post(f"/api/vocabulary/{item_id}/review", json=body)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_REQUEST"
    saved = db_session.get(VocabularyItem, uuid.UUID(item_id))
    assert saved is not None and saved.review_status == "unknown"


def test_review_vocabulary_item_not_found(client: TestClient) -> None:
    response = client.post(f"/api/vocabulary/{uuid.uuid4()}/review", json={"result": "known"})

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_review_status_is_limited_by_database(db_session: Session, user: User) -> None:
    db_session.add(VocabularyItem(user_id=user.id, word="hello", review_status="remembered"))

    with pytest.raises(IntegrityError):
        db_session.flush()


def test_record_review_returns_none_for_other_users_item(db_session: Session, user: User, other_user: User) -> None:
    theirs = VocabularyItem(user_id=other_user.id, word="secret")
    db_session.add(theirs)
    db_session.flush()

    assert vocabulary.record_review(db_session, user.id, theirs.id, "known") is None
    assert theirs.review_status == "unknown"

