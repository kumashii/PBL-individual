"""YouTube の動画 ID の正規化、英語字幕の取得、動画タイトルの取得。

字幕の取得は非公式の youtube-transcript-api を使う。ライブラリを差し替えるときは、
このモジュールの中だけを直し、API の入出力は変えない（docs/design.md 4.1）。
クラウドのサーバー（stg / 本番）からは YouTube に断られるので、そのときだけ Supadata に頼む（issue #54、#66）。
"""

import json
import logging
import re
import urllib.parse
import urllib.request
from collections.abc import Iterable

import requests
from youtube_transcript_api import (
    AgeRestricted,
    CouldNotRetrieveTranscript,
    NoTranscriptFound,
    PoTokenRequired,
    RequestBlocked,
    Transcript,
    TranscriptsDisabled,
    VideoUnavailable,
    VideoUnplayable,
    YouTubeRequestFailed,
    YouTubeTranscriptApi,
)

from app.services import supadata
from app.services.sentence_cues import merge_into_sentences
from app.services.subtitle_parser import ParsedCue, clean_text

logger = logging.getLogger("youtube_transcript")

# YouTube への1回の通信の待ち時間（秒）。設計書 9.1 の目安（30秒）に合わせる。
REQUEST_TIMEOUT_SECONDS = 30
OEMBED_TIMEOUT_SECONDS = 5
TITLE_MAX_LENGTH = 500

_VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
_YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtube-nocookie.com",
    "www.youtube-nocookie.com",
}
_SHORT_HOSTS = {"youtu.be", "www.youtu.be"}
_PATH_PREFIXES = ("embed", "shorts", "live", "v")

MESSAGE_GENERIC = (
    "YouTube から字幕を取得できませんでした。時間をおいて試すか、字幕ファイルを読み込んでください。"
)
MESSAGE_NO_ENGLISH = "この動画には英語の字幕がありません。"
MESSAGE_NO_TRANSCRIPT = "この動画には字幕がありません。字幕ファイルを読み込んでください。"
MESSAGE_NOT_FOUND = "動画が見つかりません。URL が正しいか、動画が公開されているか確認してください。"
MESSAGE_RESTRICTED = "この動画は再生の制限があるため、字幕を取得できません。"
MESSAGE_BLOCKED = (
    "YouTube への接続が一時的に制限されています。時間をおいて試すか、字幕ファイルを読み込んでください。"
)
MESSAGE_QUOTA = (
    "今月の YouTube の字幕の取り込みは、上限の回数に達しました。来月まで待つか、字幕ファイルを読み込んでください。"
)


class InvalidYoutubeInput(Exception):
    """URL や動画 ID の形が正しくないとき。message は利用者向けの日本語。"""


class TranscriptUnavailable(Exception):
    """字幕を取得できないとき。message は利用者向けの日本語。"""


def normalize_video_id(url: str | None, video_id: str | None) -> str:
    """URL または動画 ID から、11 文字の動画 ID を取り出す。両方あれば video_id を優先する。"""
    if video_id is not None and video_id.strip():
        candidate = video_id.strip()
        if _VIDEO_ID.match(candidate):
            return candidate
        raise InvalidYoutubeInput("動画 ID の形が正しくありません。11 文字の ID を入力してください。")

    if url is None or not url.strip():
        raise InvalidYoutubeInput("YouTube の URL または動画 ID を入力してください。")

    text = url.strip()
    if _VIDEO_ID.match(text):
        return text
    extracted = _video_id_from_url(text)
    if extracted is None:
        raise InvalidYoutubeInput("YouTube の動画の URL として読み取れませんでした。URL を確認してください。")
    return extracted


def _video_id_from_url(text: str) -> str | None:
    if "://" not in text:
        text = f"https://{text}"
    try:
        parsed = urllib.parse.urlsplit(text)
    except ValueError:
        return None
    if parsed.scheme not in ("http", "https"):
        return None

    host = (parsed.hostname or "").lower()
    segments = [segment for segment in parsed.path.split("/") if segment]
    candidate: str | None = None
    if host in _SHORT_HOSTS:
        candidate = segments[0] if segments else None
    elif host in _YOUTUBE_HOSTS:
        if segments == ["watch"]:
            values = urllib.parse.parse_qs(parsed.query).get("v")
            candidate = values[0] if values else None
        elif len(segments) >= 2 and segments[0] in _PATH_PREFIXES:
            candidate = segments[1]

    if candidate is not None and _VIDEO_ID.match(candidate):
        return candidate
    return None


class _TimeoutSession(requests.Session):
    """youtube-transcript-api の通信に、待ち時間の上限を付ける。"""

    def request(self, *args, **kwargs):  # type: ignore[override]
        kwargs.setdefault("timeout", REQUEST_TIMEOUT_SECONDS)
        return super().request(*args, **kwargs)


def fetch_english_transcript(video_id: str) -> list[ParsedCue]:
    """英語字幕を取得し、一文ずつの行にして返す。人が付けた字幕を優先し、無ければ自動生成の字幕を使う。"""
    api = YouTubeTranscriptApi(http_client=_TimeoutSession())
    try:
        transcript = select_english_transcript(api.list(video_id))
        fetched = transcript.fetch()
    except TranscriptUnavailable:
        raise
    except (RequestBlocked, YouTubeRequestFailed) as exc:
        # クラウドの IP だと断られる。キーがあれば Supadata に頼む（手元では家庭の回線なので、ここに来ない）。
        # 断られ方は RequestBlocked のほか、YouTube がエラーの応答を返す YouTubeRequestFailed もある（issue #66）。
        logger.warning("transcript blocked: video_id=%s reason=%s", video_id, type(exc).__name__)
        if not supadata.is_configured():
            message = MESSAGE_BLOCKED if isinstance(exc, RequestBlocked) else MESSAGE_GENERIC
            raise TranscriptUnavailable(message) from exc
        return _fetch_with_supadata(video_id)
    except CouldNotRetrieveTranscript as exc:
        logger.warning(
            "transcript unavailable: video_id=%s reason=%s",
            video_id,
            type(exc).__name__,
        )
        raise TranscriptUnavailable(_message_for(exc)) from exc
    except requests.RequestException as exc:
        logger.warning(
            "transcript unavailable: video_id=%s reason=%s",
            video_id,
            type(exc).__name__,
        )
        raise TranscriptUnavailable(MESSAGE_GENERIC) from exc

    raw_cues = snippets_to_cues(
        (snippet.text, snippet.start, snippet.duration) for snippet in fetched.snippets
    )
    return _to_sentences(
        video_id,
        raw_cues,
        f"via=youtube language={transcript.language_code} generated={transcript.is_generated}",
    )


def _fetch_with_supadata(video_id: str) -> list[ParsedCue]:
    try:
        fetched = supadata.fetch_transcript(video_id)
    except supadata.SupadataFailed as exc:
        logger.warning(
            "transcript unavailable: video_id=%s via=supadata kind=%s reason=%s",
            video_id,
            exc.kind,
            exc.reason,
        )
        raise TranscriptUnavailable(_SUPADATA_MESSAGES[exc.kind]) from exc
    # 英語が無いと、Supadata はほかの言語の字幕を返すので、ここで確かめる。
    if not _is_english(fetched.language_code):
        logger.warning(
            "transcript unavailable: video_id=%s via=supadata reason=not_english language=%s",
            video_id,
            fetched.language_code or "-",
        )
        raise TranscriptUnavailable(MESSAGE_NO_ENGLISH)
    return _to_sentences(
        video_id,
        snippets_to_cues(fetched.snippets),
        f"via=supadata language={fetched.language_code}",
    )


_SUPADATA_MESSAGES: dict[str, str] = {
    "no_transcript": MESSAGE_NO_TRANSCRIPT,
    "not_found": MESSAGE_NOT_FOUND,
    "restricted": MESSAGE_RESTRICTED,
    "quota": MESSAGE_QUOTA,
    "failed": MESSAGE_GENERIC,
}


def _to_sentences(video_id: str, raw_cues: list[ParsedCue], origin: str) -> list[ParsedCue]:
    if not raw_cues:
        logger.warning("transcript unavailable: video_id=%s reason=empty", video_id)
        raise TranscriptUnavailable("この動画の英語字幕は空でした。")
    # YouTube の字幕は文の途中で行が区切られて届くので、一文ずつにまとめ直してから保存する（issue #30）。
    cues = merge_into_sentences(raw_cues)
    logger.info(
        "transcript fetched: video_id=%s %s raw_cue_count=%d cue_count=%d",
        video_id,
        origin,
        len(raw_cues),
        len(cues),
    )
    return cues


def select_english_transcript(transcripts: Iterable[Transcript]) -> Transcript:
    """英語（en、en-US など）の字幕を選ぶ。

    優先順: 人が付けた en → 人が付けた en-* → 自動生成の en → 自動生成の en-*。
    """
    candidates = [t for t in transcripts if _is_english(t.language_code)]
    if not candidates:
        raise TranscriptUnavailable(MESSAGE_NO_ENGLISH)
    return min(
        candidates,
        key=lambda t: (t.is_generated, t.language_code.lower() != "en"),
    )


def _is_english(language_code: str) -> bool:
    code = language_code.lower()
    return code == "en" or code.startswith("en-")


def snippets_to_cues(snippets: Iterable[tuple[str, float, float]]) -> list[ParsedCue]:
    """(本文, 開始秒, 長さ秒) をミリ秒のキューに直す。本文が空のものは除く。"""
    cues: list[ParsedCue] = []
    for raw_text, start, duration in snippets:
        text = clean_text(raw_text)
        if not text:
            continue
        start_ms = max(round(start * 1000), 0)
        end_ms = max(round((start + duration) * 1000), start_ms)
        cues.append(ParsedCue(start_ms=start_ms, end_ms=end_ms, text=text))
    return cues


def _message_for(exc: CouldNotRetrieveTranscript) -> str:
    if isinstance(exc, VideoUnavailable):
        return MESSAGE_NOT_FOUND
    if isinstance(exc, TranscriptsDisabled):
        return "この動画は字幕が無効になっています。字幕ファイルを読み込んでください。"
    if isinstance(exc, NoTranscriptFound):
        return MESSAGE_NO_ENGLISH
    if isinstance(exc, (AgeRestricted, VideoUnplayable, PoTokenRequired)):
        return MESSAGE_RESTRICTED
    return MESSAGE_GENERIC


def fetch_video_title(video_id: str) -> str | None:
    """oEmbed（キー不要）で動画のタイトルを取る。取れなければ None を返す。"""
    query = urllib.parse.urlencode(
        {"url": f"https://www.youtube.com/watch?v={video_id}", "format": "json"}
    )
    try:
        with urllib.request.urlopen(
            f"https://www.youtube.com/oembed?{query}",
            timeout=OEMBED_TIMEOUT_SECONDS,
        ) as response:
            body = json.loads(response.read().decode("utf-8"))
    except Exception as exc:  # noqa: BLE001 タイトルは無くても取り込みを続ける
        logger.warning(
            "video title unavailable: video_id=%s reason=%s",
            video_id,
            type(exc).__name__,
        )
        return None

    title = body.get("title") if isinstance(body, dict) else None
    if not isinstance(title, str) or not title.strip():
        return None
    return title.strip()[:TITLE_MAX_LENGTH]
