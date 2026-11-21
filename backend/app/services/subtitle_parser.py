"""字幕ファイル（.srt / .vtt）の解析。

外部ライブラリは使わず、学習画面に必要な「開始・終了時刻（ミリ秒）と本文」だけを取り出す。
"""

import html
import logging
import re
from dataclasses import dataclass
from typing import NoReturn

logger = logging.getLogger("subtitle_parser")

SUPPORTED_EXTENSIONS = (".srt", ".vtt")

# 時刻の書き方。SRT は "00:00:01,000"、VTT は "00:00:01.000" または "00:01.000"。
_TIMESTAMP = r"(?:(\d+):)?(\d{1,2}):(\d{2})[,.](\d{3})"
_TIMING_LINE = re.compile(rf"^\s*{_TIMESTAMP}\s*-->\s*{_TIMESTAMP}(?:\s+.*)?$")
# <i>、<b>、<c.yellow>、<v Name>、<00:00:01.000> などのタグ。
_TAG = re.compile(r"<[^>]*>")
# SRT でよく使われる位置指定 {\an8} など。
_ASS_OVERRIDE = re.compile(r"\{\\[^}]*\}")
_SPACES = re.compile(r"\s+")


@dataclass(frozen=True)
class ParsedCue:
    start_ms: int
    end_ms: int
    text: str


class SubtitleParseError(Exception):
    """ファイルの中身を字幕として読めないとき。message は利用者向けの日本語。"""


class UnsupportedSubtitleFormat(Exception):
    """拡張子が .srt / .vtt 以外のとき。"""


def subtitle_format(filename: str) -> str:
    lowered = filename.lower()
    for extension in SUPPORTED_EXTENSIONS:
        if lowered.endswith(extension):
            return extension[1:]
    raise UnsupportedSubtitleFormat(filename)


def parse_subtitle_file(filename: str, data: bytes) -> list[ParsedCue]:
    """拡張子で形式を決め、UTF-8 として読んで解析する。"""
    file_format = subtitle_format(filename)
    try:
        content = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        logger.warning("failed to parse file: reason=not_utf8")
        raise SubtitleParseError(
            "文字コードを UTF-8 として読めませんでした。UTF-8 で保存したファイルを選んでください。"
        ) from exc

    if file_format == "srt":
        return parse_srt(content)
    return parse_vtt(content)


def parse_srt(content: str) -> list[ParsedCue]:
    cues: list[ParsedCue] = []
    for block in _blocks(content):
        lines = block
        # 先頭の番号行は省略されていてもよい。
        if lines and "-->" not in lines[0]:
            lines = lines[1:]
        if not lines:
            _fail("timing_missing")
        cues.extend(_cue_from_lines(lines))
    return _ensure_not_empty(cues)


def parse_vtt(content: str) -> list[ParsedCue]:
    blocks = _blocks(content)
    if not blocks or not re.match(r"^WEBVTT(?:[ \t].*)?$", blocks[0][0]):
        _fail("vtt_header_missing")

    cues: list[ParsedCue] = []
    # 1つ目のブロックはヘッダー。2行目以降のメタデータは読み飛ばす。
    for lines in blocks[1:]:
        first = lines[0]
        if first.startswith(("NOTE", "STYLE", "REGION")) and "-->" not in first:
            continue
        # タイミング行の前に、キューの識別子が1行あってもよい。
        if "-->" not in first:
            lines = lines[1:]
        if not lines:
            _fail("timing_missing")
        cues.extend(_cue_from_lines(lines))
    return _ensure_not_empty(cues)


def _blocks(content: str) -> list[list[str]]:
    normalized = content.replace("\r\n", "\n").replace("\r", "\n")
    blocks: list[list[str]] = []
    for raw in re.split(r"\n[ \t]*\n", normalized.strip()):
        lines = [line.rstrip() for line in raw.split("\n")]
        lines = [line for line in lines if line.strip()]
        if lines:
            blocks.append(lines)
    return blocks


def _cue_from_lines(lines: list[str]) -> list[ParsedCue]:
    match = _TIMING_LINE.match(lines[0])
    if match is None:
        _fail("invalid_timestamp")
    groups = match.groups()
    start_ms = _to_ms(*groups[0:4])
    end_ms = _to_ms(*groups[4:8])
    if end_ms < start_ms:
        _fail("end_before_start")

    text = clean_text(" ".join(lines[1:]))
    # 本文が空のキュー（タグだけなど）は、学習に使えないので保存しない。
    if not text:
        return []
    return [ParsedCue(start_ms=start_ms, end_ms=end_ms, text=text)]


def clean_text(raw: str) -> str:
    """タグを除き、HTML の文字参照を戻し、空白を1つにまとめる。"""
    text = _ASS_OVERRIDE.sub("", raw)
    text = _TAG.sub("", text)
    text = html.unescape(text)
    return _SPACES.sub(" ", text).strip()


def _to_ms(hours: str | None, minutes: str, seconds: str, millis: str) -> int:
    if int(seconds) >= 60 or (hours is not None and int(minutes) >= 60):
        _fail("invalid_timestamp")
    return ((int(hours or 0) * 60 + int(minutes)) * 60 + int(seconds)) * 1000 + int(millis)


def _ensure_not_empty(cues: list[ParsedCue]) -> list[ParsedCue]:
    if not cues:
        _fail("no_cues")
    return cues


def _fail(reason: str) -> NoReturn:
    logger.warning("failed to parse file: reason=%s", reason)
    raise SubtitleParseError(
        "字幕ファイルを読み込めませんでした。.srt / .vtt の形式になっているか確認してください。"
    )
