"""字幕の一文ごとの日本語訳（app/api/translation.py ほか、issue #52）のテスト。

Groq は本物を呼ばない。groq_client.chat_json を差し替える。
"""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import AiUsageDaily, CueKatakana, CueTranslation, Source, SubtitleCue, User
from app.services import ai_usage, groq_client, translation
from app.services.groq_client import AiRateLimited, AiUnavailable, ChatResult
from app.services.translation import clean_translation

LINES = [
    "I didn't think I could do it.",
    "We failed too many times,",
    "but we never\ngave up.",
    "And here we are.",
    "That's how you grow.",
]


@pytest.fixture
def groq_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """キーがある状態にする。テストの環境にはキーが無い（本物の Groq を呼ばないため）。"""
    monkeypatch.setattr(get_settings(), "groq_api_key", "test-key")


@pytest.fixture
def source(db_session: Session, user: User) -> Source:
    row = Source(user_id=user.id, source_type="file", title="sample.srt", original_filename="sample.srt")
    row.cues = [SubtitleCue(cue_index=i, start_ms=i * 1000, end_ms=i * 1000 + 900, text=t) for i, t in enumerate(LINES)]
    db_session.add(row)
    db_session.commit()
    return row


@pytest.fixture
def fake_ai(monkeypatch: pytest.MonkeyPatch):
    """chat_json を差し替え、送った指示を記録する。answer は呼ぶたびに返す中身（例外なら投げる）。"""
    calls: list[tuple[str, str]] = []

    def install(answer: object, tokens: int = 987) -> list[tuple[str, str]]:
        def chat_json(system: str, user: str) -> ChatResult:
            calls.append((system, user))
            if isinstance(answer, Exception):
                raise answer
            return ChatResult(content=answer, total_tokens=tokens)

        monkeypatch.setattr(groq_client, "chat_json", chat_json)
        return calls

    return install


def _ids(source: Source, *indexes: int) -> list[str]:
    return [str(source.cues[i].id) for i in indexes]


def _url(source_id: object) -> str:
    return f"/api/sources/{source_id}/translations"


GOOD_ANSWER = {
    "lines": [
        {"i": 0, "ja": "何度も失敗したけど、"},
        {"i": 1, "ja": " 決して\nあきらめなかった。 "},
    ]
}


# POST /api/sources/{id}/translations


def test_generate_saves_translations(
    client: TestClient, db_session: Session, source: Source, groq_key: None, fake_ai
) -> None:
    calls = fake_ai(GOOD_ANSWER)

    response = client.post(_url(source.id), json={"cue_ids": _ids(source, 1, 2)})

    assert response.status_code == 200
    assert response.json() == {
        "items": [
            {"cue_id": str(source.cues[1].id), "status": "ok", "text": "何度も失敗したけど、"},
            # 空白と改行は整える
            {"cue_id": str(source.cues[2].id), "status": "ok", "text": "決して あきらめなかった。"},
        ]
    }
    # 2 行を 1 回で頼む。前後の行を文脈として添え、改行は空白にして送る
    assert len(calls) == 1
    assert calls[0][0] == translation.SYSTEM_PROMPT
    assert calls[0][1] == (
        "context before: I didn't think I could do it.\n"
        "0: We failed too many times,\n"
        "1: but we never gave up.\n"
        "context after: And here we are.\n"
        "context after: That's how you grow."
    )
    # 確定した分だけが残ることを確かめる（本番ではリクエストの終わりに確定していない書き込みは消える）
    db_session.rollback()
    assert db_session.scalar(select(AiUsageDaily.request_count).where(AiUsageDaily.usage_date == ai_usage.today())) == 1
    assert db_session.scalar(select(AiUsageDaily.token_count).where(AiUsageDaily.usage_date == ai_usage.today())) == 987
    assert len(db_session.scalars(select(CueTranslation)).all()) == 2
    # カタカナの表には何も作らない（別々に頼む）
    assert db_session.scalars(select(CueKatakana)).all() == []


def test_generate_context_stops_at_ends_of_subtitles(
    client: TestClient, source: Source, groq_key: None, fake_ai
) -> None:
    calls = fake_ai({"lines": [{"i": 0, "ja": "できると思わなかった。"}]})

    client.post(_url(source.id), json={"cue_ids": _ids(source, 0)})

    assert calls[0][1] == (
        "0: I didn't think I could do it.\n"
        "context after: We failed too many times,\n"
        "context after: but we never gave up."
    )


def test_generate_does_not_call_ai_for_saved_lines(
    client: TestClient, db_session: Session, source: Source, groq_key: None, fake_ai
) -> None:
    calls = fake_ai(GOOD_ANSWER)
    client.post(_url(source.id), json={"cue_ids": _ids(source, 1)})
    db_session.rollback()

    second = client.post(_url(source.id), json={"cue_ids": _ids(source, 1)})

    assert second.status_code == 200
    assert second.json()["items"][0]["text"] == "何度も失敗したけど、"
    assert len(calls) == 1
    assert db_session.scalar(select(AiUsageDaily.request_count).where(AiUsageDaily.usage_date == ai_usage.today())) == 1


def test_generate_sends_only_missing_lines(
    client: TestClient, db_session: Session, source: Source, groq_key: None, fake_ai
) -> None:
    calls = fake_ai({"lines": [{"i": 0, "ja": "何度も失敗した。"}]})
    client.post(_url(source.id), json={"cue_ids": _ids(source, 1)})
    fake_ai({"lines": [{"i": 0, "ja": "そうやって成長するんだ。"}]})

    response = client.post(_url(source.id), json={"cue_ids": _ids(source, 1, 4)})

    assert response.status_code == 200
    assert calls[-1][1].splitlines()[2] == "0: That's how you grow."
    assert [item["cue_id"] for item in response.json()["items"]] == _ids(source, 1, 4)


def test_generate_marks_line_failed_when_answer_is_missing_or_not_japanese(
    client: TestClient, db_session: Session, source: Source, groq_key: None, fake_ai
) -> None:
    # 1 行目は英文をそのまま返し、2 行目は答えが無い
    calls = fake_ai({"lines": [{"i": 0, "ja": "We failed too many times,"}]})

    response = client.post(_url(source.id), json={"cue_ids": _ids(source, 1, 2)})

    assert [item["status"] for item in response.json()["items"]] == ["failed", "failed"]
    assert [item["text"] for item in response.json()["items"]] == ["", ""]
    # failed の行も保存し、同じ行を何度も頼まない
    again = client.post(_url(source.id), json={"cue_ids": _ids(source, 1, 2)})
    assert again.json()["items"][0]["status"] == "failed"
    assert len(calls) == 1


def test_generate_accepts_bare_list_answer(client: TestClient, source: Source, groq_key: None, fake_ai) -> None:
    fake_ai([{"i": 0, "ja": "何度も失敗した。"}])

    response = client.post(_url(source.id), json={"cue_ids": _ids(source, 1)})

    assert response.json()["items"][0]["text"] == "何度も失敗した。"


@pytest.mark.parametrize(
    "body",
    [{"cue_ids": []}, {}, {"cue_ids": ["not-a-uuid"]}, {"cue_ids": [str(uuid.uuid4())], "extra": 1}],
)
def test_generate_rejects_invalid_body(client: TestClient, source: Source, body: dict[str, object]) -> None:
    response = client.post(_url(source.id), json=body)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_REQUEST"


def test_generate_rejects_more_than_batch_limit(
    client: TestClient, db_session: Session, source: Source, groq_key: None, fake_ai
) -> None:
    calls = fake_ai(GOOD_ANSWER)
    extra = [SubtitleCue(source_id=source.id, cue_index=10 + i, start_ms=0, end_ms=1, text="Hi.") for i in range(16)]
    db_session.add_all(extra)
    db_session.commit()
    ids = _ids(source, 0, 1, 2, 3, 4) + [str(c.id) for c in extra]

    response = client.post(_url(source.id), json={"cue_ids": ids})

    assert len(ids) == translation.MAX_BATCH + 1
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_REQUEST"
    assert calls == []


def test_generate_accepts_exactly_batch_limit(
    client: TestClient, db_session: Session, source: Source, groq_key: None, fake_ai
) -> None:
    calls = fake_ai({"lines": []})
    extra = [SubtitleCue(source_id=source.id, cue_index=10 + i, start_ms=0, end_ms=1, text="Hi.") for i in range(15)]
    db_session.add_all(extra)
    db_session.commit()
    ids = _ids(source, 0, 1, 2, 3, 4) + [str(c.id) for c in extra]

    response = client.post(_url(source.id), json={"cue_ids": ids})

    assert len(ids) == translation.MAX_BATCH
    assert response.status_code == 200
    assert len(calls) == 1


def test_generate_rejects_cue_of_other_source(
    client: TestClient, db_session: Session, source: Source, user: User, groq_key: None, fake_ai
) -> None:
    calls = fake_ai(GOOD_ANSWER)
    other = Source(user_id=user.id, source_type="file", title="other.srt", original_filename="other.srt")
    other.cues = [SubtitleCue(cue_index=0, start_ms=0, end_ms=1, text="Other.")]
    db_session.add(other)
    db_session.commit()

    response = client.post(_url(source.id), json={"cue_ids": _ids(source, 0) + [str(other.cues[0].id)]})

    assert response.status_code == 400
    assert calls == []


def test_translations_of_other_users_source_are_not_found(
    client: TestClient, db_session: Session, other_user: User, groq_key: None, fake_ai
) -> None:
    calls = fake_ai(GOOD_ANSWER)
    theirs = Source(user_id=other_user.id, source_type="file", title="theirs.srt", original_filename="theirs.srt")
    theirs.cues = [SubtitleCue(cue_index=0, start_ms=0, end_ms=1, text="Secret.")]
    db_session.add(theirs)
    db_session.commit()

    listed = client.get(_url(theirs.id))
    generated = client.post(_url(theirs.id), json={"cue_ids": [str(theirs.cues[0].id)]})

    assert listed.status_code == 404
    assert generated.status_code == 404
    assert generated.json()["error"]["code"] == "NOT_FOUND"
    assert calls == []


def test_generate_without_api_key_is_unavailable(
    client: TestClient, db_session: Session, source: Source, fake_ai
) -> None:
    calls = fake_ai(GOOD_ANSWER)

    response = client.post(_url(source.id), json={"cue_ids": _ids(source, 1)})

    assert response.status_code == 502
    assert response.json()["error"]["code"] == "EXTERNAL_API_ERROR"
    assert calls == []
    assert db_session.scalar(select(AiUsageDaily.request_count)) is None


def test_generate_shares_daily_limit_with_katakana(
    client: TestClient, db_session: Session, source: Source, groq_key: None, fake_ai, monkeypatch: pytest.MonkeyPatch
) -> None:
    # カタカナで使った回数と合わせて数える
    monkeypatch.setattr(get_settings(), "groq_daily_request_limit", 2)
    db_session.add(AiUsageDaily(usage_date=ai_usage.today(), request_count=1))
    db_session.commit()
    calls = fake_ai(GOOD_ANSWER)

    first = client.post(_url(source.id), json={"cue_ids": _ids(source, 1)})
    second = client.post(_url(source.id), json={"cue_ids": _ids(source, 2)})

    assert first.status_code == 200
    assert second.status_code == 429
    assert second.json()["error"]["code"] == "AI_QUOTA_EXCEEDED"
    assert "訳" in second.json()["error"]["message"]
    assert len(calls) == 1


@pytest.mark.parametrize(
    ("error", "status", "code"),
    [(AiRateLimited(12.3), 429, "AI_RATE_LIMITED"), (AiUnavailable("down"), 502, "EXTERNAL_API_ERROR")],
)
def test_generate_ai_errors_are_not_saved_or_counted(
    client: TestClient,
    db_session: Session,
    source: Source,
    groq_key: None,
    fake_ai,
    error: Exception,
    status: int,
    code: str,
) -> None:
    fake_ai(error)

    response = client.post(_url(source.id), json={"cue_ids": _ids(source, 1)})

    assert response.status_code == status
    assert response.json()["error"]["code"] == code
    db_session.rollback()
    assert db_session.scalars(select(CueTranslation)).all() == []
    assert db_session.scalar(select(AiUsageDaily.request_count)) in (None, 0)


def test_rate_limited_message_tells_seconds(client: TestClient, source: Source, groq_key: None, fake_ai) -> None:
    fake_ai(AiRateLimited(12.3))

    response = client.post(_url(source.id), json={"cue_ids": _ids(source, 1)})

    assert "13 秒" in response.json()["error"]["message"]


# GET /api/sources/{id}/translations


def test_list_returns_saved_translations_only(
    client: TestClient, db_session: Session, source: Source, groq_key: None, fake_ai
) -> None:
    empty = client.get(_url(source.id))
    calls = fake_ai({"lines": [{"i": 0, "ja": "そうやって成長するんだ。"}]})
    client.post(_url(source.id), json={"cue_ids": _ids(source, 4)})

    listed = client.get(_url(source.id))

    assert empty.json() == {"items": []}
    assert listed.json() == {
        "items": [{"cue_id": str(source.cues[4].id), "status": "ok", "text": "そうやって成長するんだ。"}]
    }
    assert len(calls) == 1


def test_list_unknown_source_is_not_found(client: TestClient) -> None:
    assert client.get(_url(uuid.uuid4())).status_code == 404


def test_translation_is_deleted_with_source(
    client: TestClient, db_session: Session, source: Source, groq_key: None, fake_ai
) -> None:
    fake_ai(GOOD_ANSWER)
    client.post(_url(source.id), json={"cue_ids": _ids(source, 1)})
    db_session.rollback()

    db_session.delete(source)
    db_session.commit()

    assert db_session.scalars(select(CueTranslation)).all() == []


# 訳の整え方


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("何度も失敗した。", "何度も失敗した。"),
        ("  そうやって\n 成長する ", "そうやって 成長する"),
        ("OK、行こう", "OK、行こう"),
        ("We failed.", ""),
        ("", ""),
        (None, ""),
        (123, ""),
        (["失敗"], ""),
    ],
)
def test_clean_translation(raw: object, expected: str) -> None:
    assert clean_translation(raw) == expected


def test_clean_translation_cuts_long_text() -> None:
    assert len(clean_translation("あ" * 1000)) == translation.MAX_TEXT_LENGTH
