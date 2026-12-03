"""字幕のカタカナの読みと AI の使用回数（app/api/katakana.py ほか、issue #49）のテスト。

Groq は本物を呼ばない。katakana のテストでは groq_client.chat_json を、groq_client のテストでは requests.post を差し替える。
"""

import uuid

import pytest
import requests
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import AiUsageDaily, CueKatakana, Source, SubtitleCue, User
from app.services import ai_usage, groq_client, katakana
from app.services.groq_client import AiRateLimited, AiUnavailable, ChatResult
from app.services.katakana import align_chunks, clean_kana

LINES = [
    "We failed too many times.",
    "Don’t be afraid\nto make mistakes.",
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
    """chat_json を差し替え、送った user の指示を記録する。answer は呼ぶたびに返す中身（例外なら投げる）。"""
    calls: list[str] = []

    def install(answer: object, tokens: int = 1234) -> list[str]:
        def chat_json(system: str, user: str) -> ChatResult:
            calls.append(user)
            if isinstance(answer, Exception):
                raise answer
            return ChatResult(content=answer, total_tokens=tokens)

        monkeypatch.setattr(groq_client, "chat_json", chat_json)
        return calls

    return install


def _ids(source: Source, *indexes: int) -> list[str]:
    return [str(source.cues[i].id) for i in indexes]


GOOD_ANSWER = {
    "lines": [
        {"i": 0, "chunks": [{"t": "We failed", "k": "ウィ フェイウド"}, {"t": "too many times.", "k": "トゥー メニ タイムズ."}]},
        {"i": 1, "chunks": [{"t": "Don't be", "k": "ドンビ"}, {"t": "afraid to", "k": "アフレイド タ"}, {"t": "make mistakes.", "k": "メイク ミステイクス"}]},
        {"i": 2, "chunks": [{"t": "That's how you grow.", "k": "ザッツ ハウ ユ グロウ"}]},
    ]
}


# POST /api/sources/{id}/katakana


def test_generate_saves_readings_with_positions(
    client: TestClient, db_session: Session, source: Source, groq_key: None, fake_ai
) -> None:
    calls = fake_ai(GOOD_ANSWER)

    response = client.post(f"/api/sources/{source.id}/katakana", json={"cue_ids": _ids(source, 0, 1, 2)})

    assert response.status_code == 200
    items = response.json()["items"]
    assert [item["cue_id"] for item in items] == _ids(source, 0, 1, 2)
    assert items[0] == {
        "cue_id": str(source.cues[0].id),
        "status": "ok",
        "chunks": [
            {"start": 0, "end": 9, "kana": "ウィ フェイウド"},
            # AI が付けた「.」は外す
            {"start": 10, "end": 25, "kana": "トゥー メニ タイムズ"},
        ],
    }
    # 字幕の ’ と改行も、AI の ' と空白と同じとみなして位置を出す
    line = LINES[1]
    assert [line[c["start"] : c["end"]] for c in items[1]["chunks"]] == ["Don’t be", "afraid\nto", "make mistakes."]
    # 3 行を 1 回で頼む。改行は空白にして送る
    assert len(calls) == 1
    assert calls[0] == "0: We failed too many times.\n1: Don’t be afraid to make mistakes.\n2: That's how you grow."
    # 確定した分だけが残ることを確かめる（本番ではリクエストの終わりに確定していない書き込みは消える）
    db_session.rollback()
    assert db_session.scalar(select(AiUsageDaily.request_count).where(AiUsageDaily.usage_date == ai_usage.today())) == 1
    assert db_session.scalar(select(AiUsageDaily.token_count).where(AiUsageDaily.usage_date == ai_usage.today())) == 1234
    assert len(db_session.scalars(select(CueKatakana)).all()) == 3


def test_generate_does_not_call_ai_for_saved_lines(
    client: TestClient, db_session: Session, source: Source, groq_key: None, fake_ai
) -> None:
    calls = fake_ai(GOOD_ANSWER)
    client.post(f"/api/sources/{source.id}/katakana", json={"cue_ids": _ids(source, 0)})
    db_session.rollback()

    second = client.post(f"/api/sources/{source.id}/katakana", json={"cue_ids": _ids(source, 0)})

    assert second.status_code == 200
    assert second.json()["items"][0]["status"] == "ok"
    assert len(calls) == 1
    assert db_session.scalar(select(AiUsageDaily.request_count).where(AiUsageDaily.usage_date == ai_usage.today())) == 1


def test_generate_sends_only_missing_lines(
    client: TestClient, db_session: Session, source: Source, groq_key: None, fake_ai
) -> None:
    calls = fake_ai({"lines": [{"i": 0, "chunks": [{"t": "We failed", "k": "ウィ フェイウド"}]}]})
    client.post(f"/api/sources/{source.id}/katakana", json={"cue_ids": _ids(source, 0)})
    fake_ai({"lines": [{"i": 0, "chunks": [{"t": "That's how", "k": "ザッツ ハウ"}]}]})

    response = client.post(f"/api/sources/{source.id}/katakana", json={"cue_ids": _ids(source, 0, 2)})

    assert response.status_code == 200
    assert calls[-1] == "0: That's how you grow."
    assert [item["cue_id"] for item in response.json()["items"]] == _ids(source, 0, 2)


def test_generate_marks_line_failed_when_answer_does_not_match(
    client: TestClient, db_session: Session, source: Source, groq_key: None, fake_ai
) -> None:
    # AI が本文を書き換えた（failed → fail）。画面の単語が崩れるので、読みは付けずに failed として残す。
    calls = fake_ai({"lines": [{"i": 0, "chunks": [{"t": "We fail", "k": "ウィ フェイウ"}, {"t": "many times", "k": "メニ"}]}]})

    response = client.post(f"/api/sources/{source.id}/katakana", json={"cue_ids": _ids(source, 0)})

    assert response.json()["items"] == [{"cue_id": str(source.cues[0].id), "status": "failed", "chunks": []}]
    # failed の行も保存し、同じ行を何度も頼まない
    again = client.post(f"/api/sources/{source.id}/katakana", json={"cue_ids": _ids(source, 0)})
    assert again.json()["items"][0]["status"] == "failed"
    assert len(calls) == 1


def test_generate_accepts_bare_list_answer(
    client: TestClient, source: Source, groq_key: None, fake_ai
) -> None:
    # 試しでは {"lines": [...]} ではなく配列だけが返ることもあった
    fake_ai([{"i": 0, "chunks": [{"t": "We failed", "k": "ウィ フェイウド"}]}])

    response = client.post(f"/api/sources/{source.id}/katakana", json={"cue_ids": _ids(source, 0)})

    assert response.json()["items"][0]["chunks"] == [{"start": 0, "end": 9, "kana": "ウィ フェイウド"}]


@pytest.mark.parametrize(
    "body",
    [{"cue_ids": []}, {}, {"cue_ids": ["not-a-uuid"]}, {"cue_ids": [str(uuid.uuid4())], "extra": 1}],
)
def test_generate_rejects_invalid_body(client: TestClient, source: Source, body: dict[str, object]) -> None:
    response = client.post(f"/api/sources/{source.id}/katakana", json=body)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_REQUEST"


def test_generate_rejects_more_than_batch_limit(
    client: TestClient, db_session: Session, source: Source, groq_key: None, fake_ai
) -> None:
    calls = fake_ai(GOOD_ANSWER)
    extra = [SubtitleCue(source_id=source.id, cue_index=10 + i, start_ms=0, end_ms=1, text="Hi.") for i in range(18)]
    db_session.add_all(extra)
    db_session.commit()
    ids = _ids(source, 0, 1, 2) + [str(c.id) for c in extra]

    response = client.post(f"/api/sources/{source.id}/katakana", json={"cue_ids": ids})

    assert len(ids) == katakana.MAX_BATCH + 1
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_REQUEST"
    assert calls == []


def test_generate_rejects_cue_of_other_source(
    client: TestClient, db_session: Session, source: Source, user: User, groq_key: None, fake_ai
) -> None:
    calls = fake_ai(GOOD_ANSWER)
    other = Source(user_id=user.id, source_type="file", title="other.srt", original_filename="other.srt")
    other.cues = [SubtitleCue(cue_index=0, start_ms=0, end_ms=1, text="Other.")]
    db_session.add(other)
    db_session.commit()

    response = client.post(
        f"/api/sources/{source.id}/katakana", json={"cue_ids": _ids(source, 0) + [str(other.cues[0].id)]}
    )

    assert response.status_code == 400
    assert calls == []


def test_katakana_of_other_users_source_is_not_found(
    client: TestClient, db_session: Session, other_user: User, groq_key: None, fake_ai
) -> None:
    calls = fake_ai(GOOD_ANSWER)
    theirs = Source(user_id=other_user.id, source_type="file", title="theirs.srt", original_filename="theirs.srt")
    theirs.cues = [SubtitleCue(cue_index=0, start_ms=0, end_ms=1, text="Secret.")]
    db_session.add(theirs)
    db_session.commit()

    listed = client.get(f"/api/sources/{theirs.id}/katakana")
    generated = client.post(f"/api/sources/{theirs.id}/katakana", json={"cue_ids": [str(theirs.cues[0].id)]})

    assert listed.status_code == 404
    assert generated.status_code == 404
    assert generated.json()["error"]["code"] == "NOT_FOUND"
    assert calls == []


def test_generate_without_api_key_is_unavailable(client: TestClient, db_session: Session, source: Source, fake_ai) -> None:
    calls = fake_ai(GOOD_ANSWER)

    response = client.post(f"/api/sources/{source.id}/katakana", json={"cue_ids": _ids(source, 0)})

    assert response.status_code == 502
    assert response.json()["error"]["code"] == "EXTERNAL_API_ERROR"
    assert calls == []
    assert db_session.scalar(select(AiUsageDaily.request_count)) is None


def test_generate_stops_at_daily_limit(
    client: TestClient, db_session: Session, source: Source, groq_key: None, fake_ai, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "groq_daily_request_limit", 2)
    db_session.add(AiUsageDaily(usage_date=ai_usage.today(), request_count=2))
    db_session.commit()
    calls = fake_ai(GOOD_ANSWER)

    response = client.post(f"/api/sources/{source.id}/katakana", json={"cue_ids": _ids(source, 0)})

    assert response.status_code == 429
    assert response.json()["error"]["code"] == "AI_QUOTA_EXCEEDED"
    assert calls == []


def test_generate_counts_up_to_limit(
    client: TestClient, db_session: Session, source: Source, groq_key: None, fake_ai, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "groq_daily_request_limit", 2)
    db_session.add(AiUsageDaily(usage_date=ai_usage.today(), request_count=1))
    db_session.commit()
    fake_ai(GOOD_ANSWER)

    first = client.post(f"/api/sources/{source.id}/katakana", json={"cue_ids": _ids(source, 0)})
    second = client.post(f"/api/sources/{source.id}/katakana", json={"cue_ids": _ids(source, 1)})

    assert first.status_code == 200
    assert second.status_code == 429


@pytest.mark.parametrize(
    ("error", "status", "code"),
    [(AiRateLimited(12.3), 429, "AI_RATE_LIMITED"), (AiUnavailable("down"), 502, "EXTERNAL_API_ERROR")],
)
def test_generate_ai_errors_are_not_saved_or_counted(
    client: TestClient, db_session: Session, source: Source, groq_key: None, fake_ai, error: Exception, status: int, code: str
) -> None:
    fake_ai(error)

    response = client.post(f"/api/sources/{source.id}/katakana", json={"cue_ids": _ids(source, 0)})

    assert response.status_code == status
    assert response.json()["error"]["code"] == code
    db_session.rollback()
    assert db_session.scalars(select(CueKatakana)).all() == []
    assert db_session.scalar(select(AiUsageDaily.request_count)) in (None, 0)


def test_rate_limited_message_tells_seconds(client: TestClient, source: Source, groq_key: None, fake_ai) -> None:
    fake_ai(AiRateLimited(12.3))

    response = client.post(f"/api/sources/{source.id}/katakana", json={"cue_ids": _ids(source, 0)})

    assert "13 秒" in response.json()["error"]["message"]


# GET /api/sources/{id}/katakana


def test_list_returns_saved_readings_only(
    client: TestClient, db_session: Session, source: Source, groq_key: None, fake_ai
) -> None:
    empty = client.get(f"/api/sources/{source.id}/katakana")
    calls = fake_ai({"lines": [{"i": 0, "chunks": [{"t": "That's how", "k": "ザッツ ハウ"}]}]})
    client.post(f"/api/sources/{source.id}/katakana", json={"cue_ids": _ids(source, 2)})

    listed = client.get(f"/api/sources/{source.id}/katakana")

    assert empty.json() == {"items": []}
    assert [item["cue_id"] for item in listed.json()["items"]] == _ids(source, 2)
    assert len(calls) == 1


def test_list_unknown_source_is_not_found(client: TestClient) -> None:
    assert client.get(f"/api/sources/{uuid.uuid4()}/katakana").status_code == 404


# GET /api/ai/usage


def test_ai_usage_returns_today(client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "groq_daily_request_limit", 800)
    db_session.add(AiUsageDaily(usage_date=ai_usage.today(), request_count=3))
    db_session.commit()

    body = client.get("/api/ai/usage").json()

    assert body == {"date": ai_usage.today().isoformat(), "used": 3, "limit": 800, "remaining": 797}


def test_ai_usage_without_rows_is_zero(client: TestClient) -> None:
    body = client.get("/api/ai/usage").json()

    assert body["used"] == 0
    assert body["remaining"] == body["limit"]


# 字幕との突き合わせと、読みの整え方


def test_align_chunks_rejects_out_of_order_or_missing_text() -> None:
    assert align_chunks("We failed too many times.", [{"t": "too many", "k": "ト"}, {"t": "We", "k": "ウィ"}]) == []
    assert align_chunks("We failed too many times.", [{"t": "We fail", "k": "ウィ"}, {"t": "happy", "k": "ハ"}]) == []
    assert align_chunks("We failed.", "not a list") == []
    assert align_chunks("We failed.", [{"t": "", "k": "ウィ"}]) == []


def test_align_chunks_only_splits_on_word_boundaries() -> None:
    # 単語の途中で区切ると、画面の単語（押すと意味が出る）が崩れる
    assert align_chunks("We failed too.", [{"t": "We fail", "k": "ウィ フェイウ"}]) == []
    assert align_chunks("We failed too.", [{"t": "ailed too", "k": "エイウド"}]) == []
    # 同じ並びが単語の途中にもあるときは、単語の切れ目の方を使う
    chunks = align_chunks("often ten", [{"t": "ten", "k": "テン"}])
    assert [(c.start, c.end) for c in chunks] == [(6, 9)]
    # 記号だけのまとまりは、前後が英字でもよい
    assert align_chunks("Hi,there", [{"t": "Hi,", "k": "ハイ"}, {"t": "there", "k": "ゼア"}]) != []


def test_align_chunks_is_case_insensitive_and_skips_empty_kana() -> None:
    chunks = align_chunks("We failed too.", [{"t": "we failed", "k": "ウィ フェイウド"}, {"t": "too.", "k": "..."}])

    assert [(c.start, c.end, c.kana) for c in chunks] == [(0, 9, "ウィ フェイウド")]


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("タイムズ.", "タイムズ"),
        ("スタップ(ト) プレイン", "スタップ プレイン"),
        ("ゴウイン,", "ゴウイン"),
        ("  ア　ン  ", "ア ン"),
        ("hello", ""),
        (None, ""),
    ],
)
def test_clean_kana(raw: object, expected: str) -> None:
    assert clean_kana(raw) == expected


# groq_client（requests.post を差し替える）


class FakeResponse:
    def __init__(self, status: int, payload: object = None, headers: dict[str, str] | None = None) -> None:
        self.status_code = status
        self._payload = payload
        self.headers = headers or {}

    def json(self) -> object:
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


@pytest.fixture
def fake_post(monkeypatch: pytest.MonkeyPatch):
    sent: list[dict[str, object]] = []

    def install(result: object) -> list[dict[str, object]]:
        def post(url: str, headers: dict[str, str], json: dict[str, object], timeout: float) -> object:
            sent.append({"url": url, "headers": headers, "json": json, "timeout": timeout})
            if isinstance(result, Exception):
                raise result
            return result

        monkeypatch.setattr(groq_client.requests, "post", post)
        return sent

    return install


def _completion(content: str, tokens: int = 50) -> dict[str, object]:
    return {"choices": [{"message": {"content": content}}], "usage": {"total_tokens": tokens}}


def test_chat_json_sends_model_and_low_reasoning(fake_post, groq_key: None) -> None:
    sent = fake_post(FakeResponse(200, _completion('{"lines": []}', tokens=77)))

    result = groq_client.chat_json("system", "user")

    assert result.content == {"lines": []}
    assert result.total_tokens == 77
    assert sent[0]["url"] == "https://api.groq.com/openai/v1/chat/completions"
    assert sent[0]["headers"] == {"Authorization": "Bearer test-key"}
    body = sent[0]["json"]
    assert isinstance(body, dict)
    assert body["model"] == "openai/gpt-oss-120b"
    assert body["reasoning_effort"] == "low"
    assert body["response_format"] == {"type": "json_object"}


def test_chat_json_without_key_does_not_call(fake_post) -> None:
    sent = fake_post(FakeResponse(200, _completion("{}")))

    with pytest.raises(AiUnavailable):
        groq_client.chat_json("system", "user")
    assert sent == []


def test_chat_json_rate_limited_uses_retry_after(fake_post, groq_key: None) -> None:
    fake_post(FakeResponse(429, {}, headers={"retry-after": "7"}))

    with pytest.raises(AiRateLimited) as caught:
        groq_client.chat_json("system", "user")
    assert caught.value.retry_after_seconds == 7.0


@pytest.mark.parametrize(
    "result",
    [
        FakeResponse(500, {}),
        FakeResponse(200, ValueError("not json")),
        FakeResponse(200, _completion("not json")),
        FakeResponse(200, {"choices": []}),
        requests.Timeout("slow"),
    ],
)
def test_chat_json_failures_are_unavailable(fake_post, groq_key: None, result: object) -> None:
    fake_post(result)

    with pytest.raises(AiUnavailable):
        groq_client.chat_json("system", "user")
