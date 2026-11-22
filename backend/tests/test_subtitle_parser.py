from pathlib import Path

import pytest

from app.services.subtitle_parser import (
    ParsedCue,
    SubtitleParseError,
    UnsupportedSubtitleFormat,
    parse_subtitle_file,
    subtitle_format,
)

FIXTURES = Path(__file__).parent / "fixtures"

EXPECTED_SAMPLE_CUES = [
    ParsedCue(start_ms=1200, end_ms=3400, text="Hello, how are you?"),
    ParsedCue(start_ms=4000, end_ms=6500, text="I'm fine, thank you."),
    ParsedCue(start_ms=7000, end_ms=8250, text="See you & take care."),
]


def test_parse_srt_sample() -> None:
    data = (FIXTURES / "sample.srt").read_bytes()

    assert parse_subtitle_file("sample.srt", data) == EXPECTED_SAMPLE_CUES


def test_parse_vtt_sample() -> None:
    # ヘッダーのメタデータ、NOTE、STYLE、キューの識別子、時の省略、位置の指定、タグを含む。
    data = (FIXTURES / "sample.vtt").read_bytes()

    assert parse_subtitle_file("sample.vtt", data) == EXPECTED_SAMPLE_CUES


def test_parse_srt_with_bom_crlf_and_without_index() -> None:
    content = "﻿00:00:01,000 --> 00:00:02,000\r\nFirst line\r\n\r\n00:01:02,345 --> 01:00:00,000\r\nSecond\r\n"

    cues = parse_subtitle_file("movie.en.srt", content.encode("utf-8"))

    assert cues == [
        ParsedCue(start_ms=1000, end_ms=2000, text="First line"),
        ParsedCue(start_ms=62345, end_ms=3600000, text="Second"),
    ]


def test_parse_skips_cue_without_text() -> None:
    content = "1\n00:00:01,000 --> 00:00:02,000\n<i></i>\n\n2\n00:00:03,000 --> 00:00:04,000\nKept\n"

    cues = parse_subtitle_file("a.srt", content.encode("utf-8"))

    assert cues == [ParsedCue(start_ms=3000, end_ms=4000, text="Kept")]


@pytest.mark.parametrize(
    ("filename", "expected"),
    [("a.srt", "srt"), ("A.SRT", "srt"), ("movie.en.vtt", "vtt")],
)
def test_subtitle_format_accepts_srt_and_vtt(filename: str, expected: str) -> None:
    assert subtitle_format(filename) == expected


@pytest.mark.parametrize("filename", ["a.txt", "a.srt.txt", "srt", ""])
def test_subtitle_format_rejects_other_extensions(filename: str) -> None:
    with pytest.raises(UnsupportedSubtitleFormat):
        subtitle_format(filename)


def test_parse_rejects_non_utf8() -> None:
    data = "1\n00:00:01,000 --> 00:00:02,000\nこんにちは\n".encode("cp932")

    with pytest.raises(SubtitleParseError, match="UTF-8"):
        parse_subtitle_file("a.srt", data)


@pytest.mark.parametrize(
    ("filename", "content"),
    [
        pytest.param("a.vtt", "00:00:01.000 --> 00:00:02.000\nNo header\n", id="vtt-without-header"),
        pytest.param("a.srt", "1\n00:00:01 --> 00:00:02\nNo millis\n", id="invalid-timestamp"),
        pytest.param("a.srt", "1\n00:00:61,000 --> 00:01:02,000\nBad seconds\n", id="seconds-over-59"),
        pytest.param("a.srt", "1\n00:00:05,000 --> 00:00:04,000\nBackwards\n", id="end-before-start"),
        pytest.param("a.srt", "1\nJust text\n", id="timing-missing"),
        pytest.param("a.srt", "", id="empty-file"),
        pytest.param("a.vtt", "WEBVTT\n\nNOTE only a note\n", id="vtt-without-cues"),
    ],
)
def test_parse_rejects_broken_content(filename: str, content: str) -> None:
    with pytest.raises(SubtitleParseError):
        parse_subtitle_file(filename, content.encode("utf-8"))
