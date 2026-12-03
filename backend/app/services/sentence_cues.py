"""字幕の行を一文ずつにまとめ直す（issue #30）。

YouTube の字幕（とくに自動生成）は、文の途中で行が区切られて届く。
例: "process. It's part of our education. In" / "my case, I learned the most when I'm"
行をつなげてから文末で切り直し、学習画面で一文ずつ読めるようにする。

時刻の決め方:
- 行の途中で文が終わるときは、その位置の時刻が字幕に無い。行の時間を文字数の割合で配って見積もる。
- 自動生成字幕は、行の終了時刻が次の行の途中まで重なっている。見積もりでは、次の行の開始を
  その行の実際の終わりとみなす。
- 文が行の終わりで終わるときは、元の行の終了時刻をそのまま使う。もともと一文ずつの字幕は時刻が変わらない。
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass

from app.services.subtitle_parser import ParsedCue

# これより長い一文は途中で区切る。学習画面で 2〜3 行に収まる長さを目安にした。
MAX_SENTENCE_CHARS = 160
# 行と行の間がこれ以上空いたら、文末が無くても区切る。句読点の無い古い自動生成字幕のため。
PAUSE_SPLIT_MS = 2000

_SENTENCE_END = re.compile(r"[.?!…]$")
_CLOSING = "\"'”’)]"
# 文末のピリオドとみなさない略語（小文字で比べる）。
_ABBREVIATIONS = {"mr.", "mrs.", "ms.", "dr.", "prof.", "st.", "jr.", "sr.", "vs.", "e.g.", "i.e."}
# "U.S." のような 1 文字ずつの略語。
_INITIALISM = re.compile(r"^(?:[A-Za-z]\.){2,}$")
# [Music] や (applause) だけの行。文の一部にせず、1 行のまま残す。
_SOUND_ONLY = re.compile(r"^[\[(][^\])]*[\])]$")
_COMMA_END = re.compile(r"[,;:]$")


@dataclass(frozen=True)
class _Word:
    text: str
    start_ms: int
    # その語までで文が終わったときの終了時刻。
    end_ms: int
    # この語のあとで必ず区切る（行が音だけ、行間が長い）。
    break_after: bool = False


def merge_into_sentences(cues: Sequence[ParsedCue]) -> list[ParsedCue]:
    """字幕の行を一文ずつにまとめ直す。時刻の順に並んだ行を受け取り、同じく時刻の順で返す。"""
    sentences: list[list[_Word]] = []
    current: list[_Word] = []
    for word in _words_with_times(cues):
        current.append(word)
        if word.break_after or _ends_sentence(word.text):
            sentences.append(current)
            current = []
    if current:
        sentences.append(current)
    return [_to_cue(piece) for sentence in sentences for piece in _split_long(sentence)]


def _words_with_times(cues: Sequence[ParsedCue]) -> list[_Word]:
    words: list[_Word] = []
    for index, cue in enumerate(cues):
        next_cue = cues[index + 1] if index + 1 < len(cues) else None
        tokens = cue.text.split()
        if not tokens:
            continue

        # 見積もりに使う行の終わり。自動生成字幕の重なりを除く。
        span_end = cue.end_ms
        if next_cue is not None and cue.start_ms < next_cue.start_ms < cue.end_ms:
            span_end = next_cue.start_ms
        span = span_end - cue.start_ms

        pause_after = next_cue is not None and next_cue.start_ms - cue.end_ms >= PAUSE_SPLIT_MS
        sound_only = _SOUND_ONLY.match(cue.text) is not None
        if sound_only and words:
            # 音だけの行の前で、それまでの文を閉じる。
            words[-1] = _replace_break(words[-1])

        total_chars = len(cue.text)
        offset = 0
        for position, token in enumerate(tokens):
            offset = cue.text.index(token, offset)
            start_ms = cue.start_ms + span * offset // total_chars
            offset += len(token)
            is_last = position == len(tokens) - 1
            # 行の最後の語なら元の終了時刻を使う。途中なら、次の語が始まる位置の見積もり。
            end_ms = cue.end_ms if is_last else cue.start_ms + span * offset // total_chars
            words.append(
                _Word(
                    text=token,
                    start_ms=start_ms,
                    end_ms=end_ms,
                    break_after=is_last and (sound_only or pause_after),
                )
            )
    return words


def _replace_break(word: _Word) -> _Word:
    return _Word(text=word.text, start_ms=word.start_ms, end_ms=word.end_ms, break_after=True)


def _ends_sentence(token: str) -> bool:
    stripped = token.rstrip(_CLOSING)
    if not _SENTENCE_END.search(stripped):
        return False
    if stripped.lower() in _ABBREVIATIONS or _INITIALISM.match(stripped):
        return False
    return True


def _split_long(words: list[_Word]) -> list[list[_Word]]:
    """長すぎる文を、なるべく同じ長さの切れ端に分ける。

    先頭から上限いっぱいで切ると、最後に "same." のような短い切れ端が残る。
    切れ端の数を先に決めて目標の長さを出し、その近くで切る。目標の近くに読点（,;:）があればそこを選ぶ。
    """
    pieces: list[list[_Word]] = []
    rest = words
    while _length(rest) > MAX_SENTENCE_CHARS:
        chunks_left = -(-_length(rest) // MAX_SENTENCE_CHARS)
        target = _length(rest) / chunks_left
        # 切る位置 k（rest[:k] が前の切れ端）の候補。上限に収まるものだけ。
        candidates = [k for k in range(1, len(rest)) if _length(rest[:k]) <= MAX_SENTENCE_CHARS]
        if not candidates:
            # 1 語で上限を超えるときは、その語だけで 1 行にする。
            candidates = [1]
        # 読点で切るのは、残りが残りの切れ端の数に収まるときだけ。収まらないと切れ端が 1 つ増える。
        at_comma = [
            k
            for k in candidates
            if _COMMA_END.search(rest[k - 1].text)
            and _length(rest[:k]) >= target / 2
            and _length(rest[k:]) <= MAX_SENTENCE_CHARS * (chunks_left - 1)
        ]
        cut = min(at_comma or candidates, key=lambda k: abs(_length(rest[:k]) - target))
        pieces.append(rest[:cut])
        rest = rest[cut:]
    pieces.append(rest)
    return pieces


def _length(words: list[_Word]) -> int:
    return sum(len(word.text) for word in words) + max(len(words) - 1, 0)


def _to_cue(words: list[_Word]) -> ParsedCue:
    start_ms = words[0].start_ms
    end_ms = max(words[-1].end_ms, start_ms)
    return ParsedCue(start_ms=start_ms, end_ms=end_ms, text=" ".join(word.text for word in words))
