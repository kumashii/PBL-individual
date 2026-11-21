"""字幕の取り込み API と、ソースの取得 API のテスト。YouTube と oEmbed は差し替える。"""

import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.api import sources as sources_api
from app.models import Source, SubtitleCue
from app.services import youtube_transcript
from app.services.subtitle_parser import ParsedCue
from app.services.youtube_transcript import TranscriptUnavailable

FIXTURES = Path(__file__).parent / "fixtures"
VIDEO_ID = "jNQXAC9IVRw"
FAKE_CUES = [
    ParsedCue(start_ms=1200, end_ms=3360, text="All right, so here we are"),
    ParsedCue(start_ms=5000, end_ms=7000, text="in front of the elephants"),
]


def count(session: Session, model) -> int:
    return session.scalar(select(func.count()).select_from(model))


@pytest.fixture
def fake_youtube(monkeypatch) -> dict:
    """YouTube への接続を差し替える。呼ばれた動画 ID を記録する。"""
    calls: dict = {"transcript": [], "title": "Me at the zoo"}

    def fake_fetch(video_id: str) -> list[ParsedCue]:
        calls["transcript"].append(video_id)
        return list(FAKE_CUES)

    def fake_title(video_id: str) -> str | None:
        return calls["title"]

    monkeypatch.setattr(youtube_transcript, "fetch_english_transcript", fake_fetch)
    monkeypatch.setattr(youtube_transcript, "fetch_video_title", fake_title)
    return calls


# POST /api/sources/youtube


def test_import_youtube_saves_source_and_cues(
    client: TestClient,
    db_session: Session,
    fake_youtube: dict,
) -> None:
    response = client.post(
        "/api/sources/youtube",
        json={"url": f"https://www.youtube.com/watch?v={VIDEO_ID}&t=5s"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["source_type"] == "youtube"
    assert body["title"] == "Me at the zoo"
    assert body["youtube_video_id"] == VIDEO_ID
    assert body["original_filename"] is None
    assert body["language"] == "en"
    assert body["cue_count"] == 2
    assert fake_youtube["transcript"] == [VIDEO_ID]

    cues = db_session.scalars(
        select(SubtitleCue)
        .where(SubtitleCue.source_id == uuid.UUID(body["id"]))
        .order_by(SubtitleCue.cue_index)
    ).all()
    assert [(c.cue_index, c.start_ms, c.end_ms, c.text) for c in cues] == [
        (0, 1200, 3360, "All right, so here we are"),
        (1, 5000, 7000, "in front of the elephants"),
    ]


def test_import_youtube_uses_video_id_when_title_is_unavailable(
    client: TestClient,
    fake_youtube: dict,
) -> None:
    fake_youtube["title"] = None

    response = client.post("/api/sources/youtube", json={"video_id": VIDEO_ID})

    assert response.status_code == 201
    assert response.json()["title"] == VIDEO_ID


def test_import_youtube_twice_creates_two_sources(
    client: TestClient,
    db_session: Session,
    fake_youtube: dict,
) -> None:
    first = client.post("/api/sources/youtube", json={"video_id": VIDEO_ID})
    second = client.post("/api/sources/youtube", json={"video_id": VIDEO_ID})

    assert first.status_code == second.status_code == 201
    assert first.json()["id"] != second.json()["id"]
    assert count(db_session, Source) == 2
    assert count(db_session, SubtitleCue) == 4


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"url": "   "},
        {"url": "https://example.com/watch?v=jNQXAC9IVRw"},
        {"video_id": "bad id"},
        {"url": "x" * 2049},
    ],
    ids=["empty", "blank", "not-youtube", "bad-video-id", "too-long"],
)
def test_import_youtube_rejects_invalid_input(
    client: TestClient,
    db_session: Session,
    fake_youtube: dict,
    payload: dict,
) -> None:
    response = client.post("/api/sources/youtube", json=payload)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_REQUEST"
    assert fake_youtube["transcript"] == []
    assert count(db_session, Source) == 0


def test_import_youtube_returns_422_when_transcript_is_unavailable(
    client: TestClient,
    db_session: Session,
    monkeypatch,
) -> None:
    def fake_fetch(video_id: str) -> list[ParsedCue]:
        raise TranscriptUnavailable("この動画には英語の字幕がありません。")

    monkeypatch.setattr(youtube_transcript, "fetch_english_transcript", fake_fetch)

    response = client.post("/api/sources/youtube", json={"video_id": VIDEO_ID})

    assert response.status_code == 422
    assert response.json() == {
        "error": {
            "code": "YOUTUBE_TRANSCRIPT_UNAVAILABLE",
            "message": "この動画には英語の字幕がありません。",
            "details": {},
        }
    }
    assert count(db_session, Source) == 0


# POST /api/sources/files


@pytest.mark.parametrize("filename", ["sample.srt", "sample.vtt"])
def test_import_file_saves_source_and_cues(
    client: TestClient,
    db_session: Session,
    filename: str,
) -> None:
    data = (FIXTURES / filename).read_bytes()

    response = client.post("/api/sources/files", files={"file": (filename, data)})

    assert response.status_code == 201
    body = response.json()
    assert body["source_type"] == "file"
    assert body["title"] == filename
    assert body["original_filename"] == filename
    assert body["youtube_video_id"] is None
    assert body["cue_count"] == 3

    texts = db_session.scalars(
        select(SubtitleCue.text)
        .where(SubtitleCue.source_id == uuid.UUID(body["id"]))
        .order_by(SubtitleCue.cue_index)
    ).all()
    assert texts == ["Hello, how are you?", "I'm fine, thank you.", "See you & take care."]


def test_import_file_keeps_only_base_filename(client: TestClient) -> None:
    data = (FIXTURES / "sample.srt").read_bytes()

    response = client.post(
        "/api/sources/files",
        files={"file": ("C:\\fakepath\\movie.en.srt", data)},
    )

    assert response.status_code == 201
    assert response.json()["original_filename"] == "movie.en.srt"


def test_import_file_rejects_unsupported_extension(
    client: TestClient,
    db_session: Session,
) -> None:
    response = client.post("/api/sources/files", files={"file": ("notes.txt", b"hello")})

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "UNSUPPORTED_SUBTITLE_FORMAT"
    assert count(db_session, Source) == 0


def test_import_file_size_limit(client: TestClient, monkeypatch) -> None:
    data = (FIXTURES / "sample.srt").read_bytes()

    # 上限ちょうどは受け付け、1 バイトでも超えたら 413 にする。
    monkeypatch.setattr(sources_api, "SUBTITLE_FILE_MAX_BYTES", len(data))
    ok = client.post("/api/sources/files", files={"file": ("a.srt", data)})
    monkeypatch.setattr(sources_api, "SUBTITLE_FILE_MAX_BYTES", len(data) - 1)
    too_large = client.post("/api/sources/files", files={"file": ("a.srt", data)})

    assert ok.status_code == 201
    assert too_large.status_code == 413
    assert too_large.json()["error"]["code"] == "FILE_TOO_LARGE"


def test_import_file_rejects_file_over_2mb(client: TestClient) -> None:
    data = b"a" * (2 * 1024 * 1024 + 1)

    response = client.post("/api/sources/files", files={"file": ("big.srt", data)})

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "FILE_TOO_LARGE"


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ("1\n00:00:01,000 --> 00:00:02,000\nこんにちは\n".encode("cp932"), "UTF-8"),
        (b"this is not a subtitle file", ".srt / .vtt"),
    ],
    ids=["not-utf8", "broken"],
)
def test_import_file_rejects_unreadable_content(
    client: TestClient,
    db_session: Session,
    data: bytes,
    message: str,
) -> None:
    response = client.post("/api/sources/files", files={"file": ("a.srt", data)})

    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "INVALID_REQUEST"
    assert message in error["message"]
    assert count(db_session, Source) == 0


def test_import_file_requires_file_field(client: TestClient) -> None:
    response = client.post("/api/sources/files", data={"other": "x"})

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_REQUEST"


# GET /api/sources/{source_id}


def test_get_source_returns_cues_in_order(
    client: TestClient,
    fake_youtube: dict,
) -> None:
    created = client.post("/api/sources/youtube", json={"video_id": VIDEO_ID}).json()

    response = client.get(f"/api/sources/{created['id']}")

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == created["id"]
    assert body["title"] == "Me at the zoo"
    assert body["youtube_video_id"] == VIDEO_ID
    assert [(c["cue_index"], c["start_ms"], c["end_ms"], c["text"]) for c in body["cues"]] == [
        (0, 1200, 3360, "All right, so here we are"),
        (1, 5000, 7000, "in front of the elephants"),
    ]
    assert all(set(c) == {"id", "cue_index", "start_ms", "end_ms", "text"} for c in body["cues"])


def test_get_source_returns_404_for_unknown_id(client: TestClient) -> None:
    response = client.get(f"/api/sources/{uuid.uuid4()}")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_get_source_returns_400_for_invalid_uuid(client: TestClient) -> None:
    response = client.get("/api/sources/not-a-uuid")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_REQUEST"


# subtitle_cues の制約（マイグレーション 0002）


def test_deleting_source_deletes_its_cues(
    client: TestClient,
    db_session: Session,
    fake_youtube: dict,
) -> None:
    created = client.post("/api/sources/youtube", json={"video_id": VIDEO_ID}).json()

    # ORM を通さず SQL で消し、DB の ON DELETE CASCADE で字幕も消えることを確かめる。
    db_session.execute(delete(Source).where(Source.id == uuid.UUID(created["id"])))

    assert count(db_session, SubtitleCue) == 0
