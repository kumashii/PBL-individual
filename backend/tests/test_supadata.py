"""YouTube に断られたときに Supadata に頼む処理のテスト（issue #54）。Supadata へは接続しない。"""

import pytest
import requests
from youtube_transcript_api import (
    AgeRestricted,
    NoTranscriptFound,
    RequestBlocked,
    TranscriptsDisabled,
    VideoUnavailable,
    YouTubeRequestFailed,
)

from app.config import get_settings
from app.services import supadata, youtube_transcript
from app.services.subtitle_parser import ParsedCue
from app.services.youtube_transcript import TranscriptUnavailable, fetch_english_transcript

VIDEO_ID = "8R-sWjGS6GM"


class FakeResponse:
    def __init__(self, status_code: int, body: object) -> None:
        self.status_code = status_code
        self._body = body

    def json(self) -> object:
        if isinstance(self._body, Exception):
            raise self._body
        return self._body


def _blocked_youtube(monkeypatch, error: Exception | None = None) -> None:
    """YouTube（youtube-transcript-api）が断る状態にする。"""

    class FakeApi:
        def __init__(self, **_kwargs) -> None:
            pass

        def list(self, video_id: str):
            raise error if error is not None else RequestBlocked(video_id)

    monkeypatch.setattr(youtube_transcript, "YouTubeTranscriptApi", FakeApi)


def _fake_supadata(monkeypatch, responses: list[object]) -> list[dict]:
    """requests.get を差し替え、responses を順に返す。呼ばれた内容を返す。"""
    calls: list[dict] = []

    def fake_get(url: str, headers: dict, timeout: float):
        calls.append({"url": url, "headers": headers, "timeout": timeout})
        response = responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response

    monkeypatch.setattr(supadata.requests, "get", fake_get)
    monkeypatch.setattr(supadata.time, "sleep", lambda _seconds: None)
    return calls


@pytest.fixture
def with_key(monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "supadata_api_key", "test-key")


ENGLISH_BODY = {
    "lang": "en",
    "availableLangs": ["en"],
    "content": [
        {"text": "Hello there. How", "offset": 0, "duration": 2000, "lang": "en"},
        {"text": "are you?", "offset": 2000, "duration": 2000, "lang": "en"},
    ],
}
ENGLISH_CUES = [
    ParsedCue(start_ms=0, end_ms=1500, text="Hello there."),
    ParsedCue(start_ms=1625, end_ms=4000, text="How are you?"),
]


def test_blocked_youtube_falls_back_to_supadata(monkeypatch, with_key) -> None:
    _blocked_youtube(monkeypatch)
    calls = _fake_supadata(monkeypatch, [FakeResponse(200, ENGLISH_BODY)])

    assert fetch_english_transcript(VIDEO_ID) == ENGLISH_CUES
    assert len(calls) == 1
    url = calls[0]["url"]
    assert url.startswith("https://api.supadata.ai/v1/transcript?")
    assert f"v%3D{VIDEO_ID}" in url
    assert "lang=en" in url
    # AI での書き起こし（回数を多く使う）はしない。
    assert "mode=native" in url
    assert calls[0]["headers"] == {"x-api-key": "test-key"}
    assert calls[0]["timeout"] == supadata.REQUEST_TIMEOUT_SECONDS


def _request_failed() -> YouTubeRequestFailed:
    """本番で起きた断られ方（YouTube がエラーの応答を返す）。issue #66。"""
    return YouTubeRequestFailed(VIDEO_ID, requests.HTTPError("429 Client Error: Too Many Requests"))


def test_request_failed_youtube_falls_back_to_supadata(monkeypatch, with_key) -> None:
    _blocked_youtube(monkeypatch, _request_failed())
    calls = _fake_supadata(monkeypatch, [FakeResponse(200, ENGLISH_BODY)])

    assert fetch_english_transcript(VIDEO_ID) == ENGLISH_CUES
    assert len(calls) == 1


def test_request_failed_without_key_returns_generic_message(monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "supadata_api_key", "")
    _blocked_youtube(monkeypatch, _request_failed())
    calls = _fake_supadata(monkeypatch, [])

    with pytest.raises(TranscriptUnavailable) as raised:
        fetch_english_transcript(VIDEO_ID)
    assert str(raised.value) == youtube_transcript.MESSAGE_GENERIC
    assert calls == []


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (VideoUnavailable(VIDEO_ID), "動画が見つかりません"),
        (TranscriptsDisabled(VIDEO_ID), "字幕が無効"),
        (NoTranscriptFound(VIDEO_ID, ["en"], None), "英語の字幕がありません"),
        (AgeRestricted(VIDEO_ID), "再生の制限"),
        (requests.ConnectionError("network down"), "取得できませんでした"),
    ],
)
def test_supadata_is_not_called_for_clear_youtube_answers(
    monkeypatch, with_key, error: Exception, message: str
) -> None:
    # 理由がはっきりしている断りと、通信そのものの失敗では、無料枠を使わない。
    _blocked_youtube(monkeypatch, error)
    calls = _fake_supadata(monkeypatch, [])

    with pytest.raises(TranscriptUnavailable, match=message):
        fetch_english_transcript(VIDEO_ID)
    assert calls == []


def test_supadata_is_not_called_when_youtube_answers(monkeypatch, with_key) -> None:
    class FakeSnippet:
        def __init__(self, text: str, start: float, duration: float) -> None:
            self.text, self.start, self.duration = text, start, duration

    class FakeFetched:
        snippets = [FakeSnippet("Hello there. How", 0.0, 2.0), FakeSnippet("are you?", 2.0, 2.0)]

    class FakeTranscript:
        language_code = "en"
        is_generated = True

        def fetch(self) -> FakeFetched:
            return FakeFetched()

    class FakeApi:
        def __init__(self, **_kwargs) -> None:
            pass

        def list(self, video_id: str):
            return [FakeTranscript()]

    monkeypatch.setattr(youtube_transcript, "YouTubeTranscriptApi", FakeApi)
    calls = _fake_supadata(monkeypatch, [])

    assert fetch_english_transcript(VIDEO_ID) == ENGLISH_CUES
    assert calls == []


def test_without_key_returns_blocked_message(monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "supadata_api_key", "  ")
    _blocked_youtube(monkeypatch)
    calls = _fake_supadata(monkeypatch, [])

    with pytest.raises(TranscriptUnavailable, match="一時的に制限"):
        fetch_english_transcript(VIDEO_ID)
    assert calls == []


def test_non_english_transcript_is_rejected(monkeypatch, with_key) -> None:
    _blocked_youtube(monkeypatch)
    body = {
        "lang": "ja",
        "availableLangs": ["ja"],
        "content": [{"text": "こんにちは", "offset": 0, "duration": 1000, "lang": "ja"}],
    }
    _fake_supadata(monkeypatch, [FakeResponse(200, body)])

    with pytest.raises(TranscriptUnavailable, match="英語の字幕がありません"):
        fetch_english_transcript(VIDEO_ID)


def test_regional_english_is_accepted(monkeypatch, with_key) -> None:
    _blocked_youtube(monkeypatch)
    body = dict(ENGLISH_BODY, lang="en-US")
    _fake_supadata(monkeypatch, [FakeResponse(200, body)])

    assert fetch_english_transcript(VIDEO_ID) == ENGLISH_CUES


def test_empty_transcript_is_rejected(monkeypatch, with_key) -> None:
    _blocked_youtube(monkeypatch)
    body = {"lang": "en", "availableLangs": ["en"], "content": [{"text": "  ", "offset": 0, "duration": 1}]}
    _fake_supadata(monkeypatch, [FakeResponse(200, body)])

    with pytest.raises(TranscriptUnavailable, match="空でした"):
        fetch_english_transcript(VIDEO_ID)


@pytest.mark.parametrize(
    ("response", "message"),
    [
        (FakeResponse(206, {"error": "transcript-unavailable"}), "この動画には字幕がありません"),
        (FakeResponse(404, {"error": "not-found"}), "動画が見つかりません"),
        (FakeResponse(403, {"error": "forbidden"}), "再生の制限"),
        (
            FakeResponse(429, {"error": "limit-exceeded", "details": "Plan usage limit was exceeded."}),
            "今月の YouTube の字幕の取り込みは、上限",
        ),
        (
            FakeResponse(
                429, {"error": "limit-exceeded", "details": "Request rate limit on current plan was exceeded."}
            ),
            "取得できませんでした",
        ),
        (FakeResponse(401, {"error": "unauthorized"}), "取得できませんでした"),
        (FakeResponse(500, ValueError("not json")), "取得できませんでした"),
        (FakeResponse(200, ValueError("not json")), "取得できませんでした"),
        (FakeResponse(200, {"unexpected": True}), "取得できませんでした"),
        (requests.Timeout("slow"), "取得できませんでした"),
    ],
)
def test_supadata_failures_are_mapped(monkeypatch, with_key, response: object, message: str) -> None:
    _blocked_youtube(monkeypatch)
    _fake_supadata(monkeypatch, [response])

    with pytest.raises(TranscriptUnavailable, match=message):
        fetch_english_transcript(VIDEO_ID)


def test_long_video_waits_for_job(monkeypatch, with_key) -> None:
    _blocked_youtube(monkeypatch)
    calls = _fake_supadata(
        monkeypatch,
        [
            FakeResponse(202, {"jobId": "job/1"}),
            FakeResponse(200, {"status": "active"}),
            FakeResponse(200, dict(ENGLISH_BODY, status="completed")),
        ],
    )

    assert fetch_english_transcript(VIDEO_ID) == ENGLISH_CUES
    assert calls[1]["url"] == "https://api.supadata.ai/v1/transcript/job%2F1"
    assert len(calls) == 3


def test_failed_job_is_mapped(monkeypatch, with_key) -> None:
    _blocked_youtube(monkeypatch)
    _fake_supadata(
        monkeypatch,
        [FakeResponse(202, {"jobId": "job1"}), FakeResponse(200, {"status": "failed", "error": "x"})],
    )

    with pytest.raises(TranscriptUnavailable, match="取得できませんでした"):
        fetch_english_transcript(VIDEO_ID)


def test_job_gives_up_after_wait_limit(monkeypatch, with_key) -> None:
    _blocked_youtube(monkeypatch)
    _fake_supadata(
        monkeypatch,
        [FakeResponse(202, {"jobId": "job1"})] + [FakeResponse(200, {"status": "queued"})] * 5,
    )
    clock = iter([0.0, 10.0, 70.0])
    monkeypatch.setattr(supadata.time, "monotonic", lambda: next(clock))

    with pytest.raises(TranscriptUnavailable, match="取得できませんでした"):
        fetch_english_transcript(VIDEO_ID)


def test_parse_skips_broken_chunks() -> None:
    parsed = supadata._parse(
        {
            "lang": "en",
            "content": [
                {"text": "ok", "offset": 1500, "duration": 500},
                {"text": "no time"},
                {"text": "bool", "offset": True, "duration": 1},
                "not a dict",
            ],
        }
    )

    assert parsed.language_code == "en"
    assert parsed.snippets == [("ok", 1.5, 0.5)]
