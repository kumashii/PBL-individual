"""YouTube まわりのサービスの単体テスト。YouTube へは接続しない。"""

import io
import json
from dataclasses import dataclass

import pytest
import requests
from youtube_transcript_api import RequestBlocked, TranscriptsDisabled, VideoUnavailable

from app.services import youtube_transcript
from app.services.subtitle_parser import ParsedCue
from app.services.youtube_transcript import (
    InvalidYoutubeInput,
    TranscriptUnavailable,
    fetch_english_transcript,
    fetch_video_title,
    normalize_video_id,
    select_english_transcript,
    snippets_to_cues,
)

VIDEO_ID = "jNQXAC9IVRw"


# normalize_video_id


@pytest.mark.parametrize(
    "url",
    [
        f"https://www.youtube.com/watch?v={VIDEO_ID}",
        f"https://www.youtube.com/watch?feature=share&v={VIDEO_ID}&t=10s",
        f"http://m.youtube.com/watch?v={VIDEO_ID}",
        f"youtube.com/watch?v={VIDEO_ID}",
        f"https://youtu.be/{VIDEO_ID}?si=abc",
        f"https://www.youtube.com/shorts/{VIDEO_ID}",
        f"https://www.youtube.com/embed/{VIDEO_ID}",
        f"https://www.youtube-nocookie.com/embed/{VIDEO_ID}",
        f"https://www.youtube.com/live/{VIDEO_ID}",
        f"https://www.youtube.com/v/{VIDEO_ID}",
        f"https://music.youtube.com/watch?v={VIDEO_ID}",
        f"  {VIDEO_ID}  ",
    ],
)
def test_normalize_video_id_from_url(url: str) -> None:
    assert normalize_video_id(url, None) == VIDEO_ID


def test_normalize_video_id_prefers_video_id() -> None:
    assert normalize_video_id("https://youtu.be/AAAAAAAAAAA", VIDEO_ID) == VIDEO_ID


@pytest.mark.parametrize(
    ("url", "video_id"),
    [
        (None, None),
        ("   ", None),
        ("https://example.com/watch?v=jNQXAC9IVRw", None),
        ("https://www.youtube.com/watch", None),
        ("https://www.youtube.com/watch?v=short", None),
        ("https://www.youtube.com/channel/UCxxxxxxxxxx", None),
        ("javascript:alert(1)", None),
        ("ftp://youtu.be/jNQXAC9IVRw", None),
        (None, "not a valid id"),
    ],
)
def test_normalize_video_id_rejects_invalid_input(
    url: str | None,
    video_id: str | None,
) -> None:
    with pytest.raises(InvalidYoutubeInput):
        normalize_video_id(url, video_id)


# select_english_transcript


@dataclass
class FakeTranscript:
    language_code: str
    is_generated: bool


def test_select_prefers_manual_english() -> None:
    manual = FakeTranscript("en", False)
    generated = FakeTranscript("en", True)

    assert select_english_transcript([generated, manual]) is manual


def test_select_prefers_manual_regional_english_over_generated() -> None:
    manual_gb = FakeTranscript("en-GB", False)
    generated = FakeTranscript("en", True)

    assert select_english_transcript([generated, manual_gb]) is manual_gb


def test_select_uses_generated_when_no_manual_english() -> None:
    generated = FakeTranscript("en", True)

    assert select_english_transcript([FakeTranscript("ja", False), generated]) is generated


def test_select_fails_without_english() -> None:
    with pytest.raises(TranscriptUnavailable, match="英語の字幕がありません"):
        select_english_transcript([FakeTranscript("ja", False), FakeTranscript("de", True)])


# snippets_to_cues


def test_snippets_to_cues_converts_seconds_and_cleans_text() -> None:
    cues = snippets_to_cues(
        [
            ("All right, so here we are,\nin front of the elephants", 1.2, 2.16),
            ("   ", 4.0, 1.0),
            ("Tom &amp; Jerry", 5.0, 0.5),
        ]
    )

    assert cues == [
        ParsedCue(start_ms=1200, end_ms=3360, text="All right, so here we are, in front of the elephants"),
        ParsedCue(start_ms=5000, end_ms=5500, text="Tom & Jerry"),
    ]


# fetch_english_transcript（ライブラリを差し替える）


def _patch_api(monkeypatch, list_side_effect: Exception) -> None:
    class FakeApi:
        def __init__(self, **_kwargs) -> None:
            pass

        def list(self, video_id: str):
            raise list_side_effect

    monkeypatch.setattr(youtube_transcript, "YouTubeTranscriptApi", FakeApi)


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (TranscriptsDisabled(VIDEO_ID), "字幕が無効"),
        (VideoUnavailable(VIDEO_ID), "動画が見つかりません"),
        (RequestBlocked(VIDEO_ID), "一時的に制限"),
        (requests.ConnectionError("network down"), "取得できませんでした"),
    ],
)
def test_fetch_english_transcript_maps_errors(
    monkeypatch,
    error: Exception,
    message: str,
) -> None:
    _patch_api(monkeypatch, error)

    with pytest.raises(TranscriptUnavailable, match=message):
        fetch_english_transcript(VIDEO_ID)


def test_fetch_english_transcript_returns_one_sentence_per_line(monkeypatch) -> None:
    @dataclass
    class FakeSnippet:
        text: str
        start: float
        duration: float

    class FakeFetched:
        snippets = [
            FakeSnippet("Hello there. How", 0.0, 2.0),
            FakeSnippet("are you?", 2.0, 2.0),
        ]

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

    assert fetch_english_transcript(VIDEO_ID) == [
        ParsedCue(start_ms=0, end_ms=1500, text="Hello there."),
        ParsedCue(start_ms=1625, end_ms=4000, text="How are you?"),
    ]


# fetch_video_title（oEmbed を差し替える）


def test_fetch_video_title_reads_oembed(monkeypatch) -> None:
    def fake_urlopen(url: str, timeout: float):
        assert url.startswith("https://www.youtube.com/oembed?")
        return io.BytesIO(json.dumps({"title": "  Me at the zoo "}).encode("utf-8"))

    monkeypatch.setattr(youtube_transcript.urllib.request, "urlopen", fake_urlopen)

    assert fetch_video_title(VIDEO_ID) == "Me at the zoo"


def test_fetch_video_title_returns_none_on_error(monkeypatch) -> None:
    def fake_urlopen(url: str, timeout: float):
        raise OSError("network down")

    monkeypatch.setattr(youtube_transcript.urllib.request, "urlopen", fake_urlopen)

    assert fetch_video_title(VIDEO_ID) is None
