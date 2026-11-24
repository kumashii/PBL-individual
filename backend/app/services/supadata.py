"""Supadata（字幕を取ってくれる外部サービス）を呼ぶ処理（issue #54）。

stg / 本番の API はクラウドのサーバーで動くので、YouTube に字幕の取得を断られる（RequestBlocked）。
そのときだけ、youtube_transcript から呼ぶ。YouTube に取りに行くのは Supadata のサーバーなので断られにくい。
無料プランは月 100 回（字幕のある動画は 1 本で 1 回）。使い切ると次の月まで取れない（自動の課金は無い）。
API キーはログに出さない。
"""

import logging
import time
import urllib.parse
from dataclasses import dataclass
from typing import Literal

import requests

from app.config import get_settings

logger = logging.getLogger("supadata")

BASE_URL = "https://api.supadata.ai/v1"
# 1 回の通信の待ち時間。2026-11-24 の試しでは、7 分の動画で 5 秒だった。
REQUEST_TIMEOUT_SECONDS = 30
# 長い動画は、すぐには返らず「あとで取りに来て」（202 と jobId）になることがある。待つのは合わせて 60 秒まで。
JOB_WAIT_SECONDS = 60
JOB_POLL_INTERVAL_SECONDS = 1.0

FailureKind = Literal["no_transcript", "not_found", "restricted", "quota", "failed"]


class SupadataFailed(Exception):
    """字幕を取れなかった。kind で理由を分け、利用者向けの文は呼ぶ側で決める。"""

    def __init__(self, kind: FailureKind, reason: str) -> None:
        super().__init__(reason)
        self.kind = kind
        self.reason = reason


@dataclass(frozen=True)
class SupadataTranscript:
    language_code: str
    # (本文, 開始秒, 長さ秒)。youtube_transcript.snippets_to_cues にそのまま渡せる形。
    snippets: list[tuple[str, float, float]]


def is_configured() -> bool:
    return bool(get_settings().supadata_api_key.strip())


def fetch_transcript(video_id: str) -> SupadataTranscript:
    """動画の英語字幕を取る。すでにある字幕だけを使い、AI での書き起こしはしない（mode=native。回数を多く使うため）。"""
    key = get_settings().supadata_api_key.strip()
    if not key:
        raise SupadataFailed("failed", "SUPADATA_API_KEY is not set")

    query = urllib.parse.urlencode(
        {
            "url": f"https://www.youtube.com/watch?v={video_id}",
            "lang": "en",
            "text": "false",
            "mode": "native",
        }
    )
    body = _get(f"{BASE_URL}/transcript?{query}", key)
    if isinstance(body, dict) and "jobId" in body and "content" not in body:
        body = _wait_for_job(str(body["jobId"]), key)
    return _parse(body)


def _get(url: str, key: str) -> object:
    try:
        response = requests.get(url, headers={"x-api-key": key}, timeout=REQUEST_TIMEOUT_SECONDS)
    except requests.RequestException as exc:
        raise SupadataFailed("failed", type(exc).__name__) from exc

    if response.status_code in (200, 202):
        try:
            return response.json()
        except ValueError as exc:
            raise SupadataFailed("failed", "invalid json") from exc
    raise _failure_from(response)


def _failure_from(response: requests.Response) -> SupadataFailed:
    code = ""
    details = ""
    try:
        payload = response.json()
        if isinstance(payload, dict):
            code = str(payload.get("error", ""))
            details = str(payload.get("details", ""))
    except ValueError:
        pass
    reason = f"status={response.status_code} error={code or '-'}"

    # 206 は「この動画に字幕が無い」。回数は 1 回使われる。
    if response.status_code == 206 or code == "transcript-unavailable":
        return SupadataFailed("no_transcript", reason)
    if response.status_code == 404:
        return SupadataFailed("not_found", reason)
    if response.status_code == 403:
        return SupadataFailed("restricted", reason)
    # 429 は、月の回数を使い切ったときと、1 秒あたりの上限のときがあり、details で見分ける。
    if response.status_code == 429 and "usage limit" in details.lower():
        return SupadataFailed("quota", reason)
    return SupadataFailed("failed", reason)


def _wait_for_job(job_id: str, key: str) -> object:
    deadline = time.monotonic() + JOB_WAIT_SECONDS
    url = f"{BASE_URL}/transcript/{urllib.parse.quote(job_id, safe='')}"
    while True:
        body = _get(url, key)
        status = body.get("status") if isinstance(body, dict) else None
        if status == "completed":
            return body
        if status == "failed":
            raise SupadataFailed("failed", "job failed")
        if time.monotonic() >= deadline:
            raise SupadataFailed("failed", "job timeout")
        time.sleep(JOB_POLL_INTERVAL_SECONDS)


def _parse(body: object) -> SupadataTranscript:
    if not isinstance(body, dict) or not isinstance(body.get("content"), list):
        raise SupadataFailed("failed", "unexpected body")
    language = body.get("lang")
    snippets: list[tuple[str, float, float]] = []
    for chunk in body["content"]:
        if not isinstance(chunk, dict):
            continue
        text = chunk.get("text")
        offset = chunk.get("offset")
        duration = chunk.get("duration")
        if not isinstance(text, str) or not _is_number(offset) or not _is_number(duration):
            continue
        snippets.append((text, offset / 1000, duration / 1000))
    return SupadataTranscript(
        language_code=language if isinstance(language, str) else "",
        snippets=snippets,
    )


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)
