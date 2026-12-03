"""字幕の行を一文ずつにまとめ直す処理（app/services/sentence_cues.py）のテスト。"""

from app.services.sentence_cues import MAX_SENTENCE_CHARS, merge_into_sentences
from app.services.subtitle_parser import ParsedCue


def _texts(cues: list[ParsedCue]) -> list[str]:
    return [cue.text for cue in cues]


def test_joins_lines_and_splits_at_sentence_end_inside_line() -> None:
    cues = [
        ParsedCue(start_ms=0, end_ms=2000, text="Hello there. How"),
        ParsedCue(start_ms=2000, end_ms=4000, text="are you?"),
    ]

    # 1 行目は 16 文字で 2000ms。"there." の終わり（12 文字目）は 1500ms、"How"（13 文字目から）は 1625ms と見積もる。
    assert merge_into_sentences(cues) == [
        ParsedCue(start_ms=0, end_ms=1500, text="Hello there."),
        ParsedCue(start_ms=1625, end_ms=4000, text="How are you?"),
    ]


def test_overlapping_auto_captions_use_next_start_as_line_end() -> None:
    # 自動生成字幕は、行の終了時刻が次の行の途中まで重なる。1 行目の実際の長さは次の行が始まる 1000ms までとみなす。
    cues = [
        ParsedCue(start_ms=0, end_ms=3000, text="one two. three"),
        ParsedCue(start_ms=1000, end_ms=4000, text="four five."),
    ]

    assert merge_into_sentences(cues) == [
        ParsedCue(start_ms=0, end_ms=571, text="one two."),
        ParsedCue(start_ms=642, end_ms=4000, text="three four five."),
    ]


def test_sentence_per_line_subtitles_are_unchanged() -> None:
    # sample.srt のように、もともと一文ずつの字幕は、本文も時刻も変わらない。
    cues = [
        ParsedCue(start_ms=1200, end_ms=3400, text="Hello, how are you?"),
        ParsedCue(start_ms=4000, end_ms=6500, text="I'm fine, thank you."),
        ParsedCue(start_ms=7000, end_ms=9000, text="Let's start the lesson!"),
    ]

    assert merge_into_sentences(cues) == cues


def test_keeps_all_words_in_order_and_start_times_ascending() -> None:
    cues = [
        ParsedCue(start_ms=6560, end_ms=13360, text="Nobody's perfect. We failed too many"),
        ParsedCue(start_ms=9480, end_ms=16880, text="times. Uh we have so many uncertainty in"),
        ParsedCue(start_ms=13360, end_ms=19520, text="our life that we have to be capable when"),
        ParsedCue(start_ms=16880, end_ms=20960, text="we are down to stand up. It's it's part"),
        ParsedCue(start_ms=19520, end_ms=24880, text="of the journey."),
    ]

    merged = merge_into_sentences(cues)

    assert _texts(merged) == [
        "Nobody's perfect.",
        "We failed too many times.",
        "Uh we have so many uncertainty in our life that we have to be capable when we are down to stand up.",
        "It's it's part of the journey.",
    ]
    assert merged[0].start_ms == 6560
    assert merged[-1].end_ms == 24880
    assert all(a.start_ms <= b.start_ms for a, b in zip(merged, merged[1:]))
    assert all(cue.start_ms <= cue.end_ms for cue in merged)


def test_splits_too_long_sentence_into_balanced_pieces() -> None:
    # 句読点の無い長い文。上限いっぱいで切ると短い切れ端が残るので、なるべく同じ長さに分ける。
    words = [f"word{i:02d}" for i in range(40)]  # 6 文字 × 40 語 + 空白 39 = 279 文字
    cues = [ParsedCue(start_ms=i * 1000, end_ms=(i + 1) * 1000, text=" ".join(words[i * 4 : i * 4 + 4])) for i in range(10)]

    merged = merge_into_sentences(cues)

    assert len(merged) == 2
    assert all(len(cue.text) <= MAX_SENTENCE_CHARS for cue in merged)
    assert abs(len(merged[0].text) - len(merged[1].text)) <= 7
    assert " ".join(_texts(merged)).split() == words
    # 後ろの切れ端は、前の切れ端が終わったあとに始まる。
    assert merged[0].end_ms <= merged[1].start_ms


def test_long_sentence_prefers_comma() -> None:
    # 221 文字で 2 つに分ける。目標は 110 文字ほどだが、71 文字目の読点で切るほうが読みやすい。
    head = "x" * 70 + ","
    tail = " ".join(["yyyyyyyyy"] * 15)
    cues = [ParsedCue(start_ms=0, end_ms=10000, text=f"{head} {tail}")]

    assert _texts(merge_into_sentences(cues)) == [head, tail]


def test_long_sentence_skips_comma_that_leaves_too_long_rest() -> None:
    # 読点（71 文字目）で切ると残りが 179 文字で上限を超え、3 つに分かれてしまう。読点を使わず 2 つに分ける。
    head = "x" * 70 + ","
    tail = " ".join(["yyyyyyyyy"] * 18)
    cues = [ParsedCue(start_ms=0, end_ms=10000, text=f"{head} {tail}")]

    merged = merge_into_sentences(cues)

    assert len(merged) == 2
    assert all(len(cue.text) <= MAX_SENTENCE_CHARS for cue in merged)


def test_sentence_ending_at_line_end_keeps_original_end() -> None:
    # 行の終わりで文が終わるときは、次の行と重なっていても元の終了時刻を使う。
    # 学習画面は、重なったところでは後から始まった行を再生中として扱う。
    cues = [
        ParsedCue(start_ms=0, end_ms=3000, text="one two."),
        ParsedCue(start_ms=1000, end_ms=4000, text="three four."),
    ]

    assert merge_into_sentences(cues) == cues


def test_long_pause_splits_unpunctuated_captions() -> None:
    cues = [
        ParsedCue(start_ms=0, end_ms=1000, text="so this is"),
        ParsedCue(start_ms=1000, end_ms=2000, text="the first part"),
        ParsedCue(start_ms=5000, end_ms=6000, text="and this is another"),
    ]

    assert _texts(merge_into_sentences(cues)) == ["so this is the first part", "and this is another"]


def test_abbreviations_do_not_end_sentence() -> None:
    cues = [
        ParsedCue(start_ms=0, end_ms=2000, text="Mr. Smith moved to the U.S. last"),
        ParsedCue(start_ms=2000, end_ms=3000, text="year. He likes it."),
    ]

    assert _texts(merge_into_sentences(cues)) == ["Mr. Smith moved to the U.S. last year.", "He likes it."]


def test_sentence_end_with_closing_quote() -> None:
    cues = [ParsedCue(start_ms=0, end_ms=2000, text='He said "stop!" Then he left.')]

    assert _texts(merge_into_sentences(cues)) == ['He said "stop!"', "Then he left."]


def test_sound_only_line_stays_alone() -> None:
    cues = [
        ParsedCue(start_ms=0, end_ms=1000, text="and then we"),
        ParsedCue(start_ms=1000, end_ms=3000, text="[Music]"),
        ParsedCue(start_ms=3000, end_ms=4000, text="went home."),
    ]

    assert _texts(merge_into_sentences(cues)) == ["and then we", "[Music]", "went home."]


def test_empty_input_returns_empty_list() -> None:
    assert merge_into_sentences([]) == []
