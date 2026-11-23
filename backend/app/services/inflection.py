"""変化形の単語（failed、friends、working など）を、元の形で英和辞書から引く（issue #43）。

英和辞書 EJDict は、元の形（fail）は載せているが、規則どおりの変化形（failed）は載せていない。
不規則な変化（ran → 「runの過去形」）は載っているので、ここでは扱わない。
そのままの形で英和辞書に載っていない語だけを、語尾を外した元の形で引き直す（呼び出し側が先にそのままの形で引く）。

比較級（-er / -est）は扱わない。teacher のような -er で終わる名詞と見分けにくく、誤った元の形を出しやすいため。
"""

import re
from dataclasses import dataclass

from app.services import ejdict

PLURAL = "複数形・3人称単数"
PAST = "過去形・過去分詞"
ING = "-ing形"

# 元の形の長さの下限。短すぎる語尾の外し方（ted → te など）で、無関係の見出しに当たらないようにする。
MIN_BASE_LENGTH = 2

# 日本語の動詞の言い切りの形は、う段の音で終わる（走る、働く、愛する、足す）。名詞（工場、仕事）や
# 形容詞（赤い）はそうならないので、意味が動詞かどうかの見分けに使う。EJDict は品詞を書いていないため。
_VERB_ENDINGS = tuple("るうくすつぬぶむぐ")
# 意味の後ろに付く補足（《+with+名》や (…から)）。動詞かどうかを見るときは外す。
_TRAILING_NOTES = re.compile(r"(《[^》]*》|\([^)]*\)|\s)+$")
# 1 つの意味の中で、言い換えは「,」や「;」で区切られている。
_ALTERNATIVES = re.compile(r"([,;])")
_VOWELS = set("aeiou")


@dataclass(frozen=True)
class BaseForm:
    word: str
    inflection: str


@dataclass(frozen=True)
class InflectedMeanings:
    base_form: str
    inflection: str
    meanings: list[str]


def lookup_base_form(word: str) -> InflectedMeanings | None:
    """元の形の候補を順に英和辞書で引き、最初に見つかったものの日本語の意味を返す。どれにも無ければ None。"""
    for candidate in base_form_candidates(word):
        meanings = ejdict.all_meanings(candidate.word)
        if not meanings:
            continue
        if candidate.inflection in (PAST, ING):
            meanings = _verbs_first(meanings)
        if candidate.inflection == PAST:
            meanings = [to_past(meaning) for meaning in meanings]
        return InflectedMeanings(
            base_form=candidate.word,
            inflection=candidate.inflection,
            meanings=_unique(meanings)[: ejdict.MAX_MEANINGS],
        )
    return None


def base_form_candidates(word: str) -> list[BaseForm]:
    """語尾から、元の形の候補を確からしい順に並べる。

    どの候補が正しいかは語尾だけでは決まらない（used → use、worked → work）。
    英和辞書に載っている候補を正しいとみなすので、ここでは考えられるものを並べるだけにする。
    """
    if not word.isascii() or not word.isalpha():
        # I'm や world's のようにアポストロフィを含む語は、ここでは扱わない（'s は dictionary が外す）。
        return []

    # -s / -d を外すだけの候補を先にする。dies → die、died → die を、-ies / -ied の規則（→ dy）より先に当てるため。
    candidates: list[BaseForm] = []
    if word.endswith("s"):
        candidates.append(BaseForm(word[:-1], PLURAL))  # friends → friend、makes → make、dies → die
    if word.endswith("ies"):
        candidates.append(BaseForm(word[:-3] + "y", PLURAL))  # studies → study
    if word.endswith("es"):
        candidates.append(BaseForm(word[:-2], PLURAL))  # watches → watch、goes → go
    if word.endswith("ed"):
        candidates.append(BaseForm(word[:-1], PAST))  # loved → love、died → die
    if word.endswith("ied"):
        candidates.append(BaseForm(word[:-3] + "y", PAST))  # studied → study
    if word.endswith("ed"):
        candidates.append(BaseForm(word[:-2], PAST))  # worked → work
        undoubled = _undouble(word[:-2])
        if undoubled:
            candidates.append(BaseForm(undoubled, PAST))  # stopped → stop
    if word.endswith("ing"):
        candidates.append(BaseForm(word[:-3], ING))  # working → work
        candidates.append(BaseForm(word[:-3] + "e", ING))  # making → make
        undoubled = _undouble(word[:-3])
        if undoubled:
            candidates.append(BaseForm(undoubled, ING))  # running → run

    seen: set[str] = set()
    result: list[BaseForm] = []
    for candidate in candidates:
        if len(candidate.word) >= MIN_BASE_LENGTH and candidate.word != word and candidate.word not in seen:
            seen.add(candidate.word)
            result.append(candidate)
    return result


def to_past(meaning: str) -> str:
    """「〜する」で終わる言い換えだけを「〜した」にする。

    「行く → 行った」「読む → 読んだ」のように、ほかの動詞は変わり方がばらばらで、機械的に変えると
    誤った日本語が出やすい。誤った日本語は学習者に害が大きいので、確実に変えられる「〜する」だけを変える（issue #43）。
    """
    return "".join(_part_to_past(part) for part in _ALTERNATIVES.split(meaning))


def _part_to_past(part: str) -> str:
    # 「勉強する《+at(on)+名》」のように後ろに補足が付いていても、補足の前で判断する。
    notes = _TRAILING_NOTES.search(part)
    end = notes.start() if notes else len(part)
    body, rest = part[:end], part[end:]
    if body.endswith("する"):
        return body[:-2] + "した" + rest
    return part


def _verbs_first(meanings: list[str]) -> list[str]:
    # -ed / -ing は動詞の形なので、動詞の意味を前に出す。work や love は名詞の意味が先に並び、
    # 件数を絞ると動詞の意味が入らず、worked に「仕事,労働」と出てしまうため。並びはそれぞれの中で保つ。
    verbs = [meaning for meaning in meanings if _looks_like_verb(meaning)]
    return verbs + [meaning for meaning in meanings if not _looks_like_verb(meaning)]


def _looks_like_verb(meaning: str) -> bool:
    return _TRAILING_NOTES.sub("", meaning).endswith(_VERB_ENDINGS)


def _undouble(stem: str) -> str | None:
    # stopp → stop、runn → run。子音が 2 つ重なっているときだけ 1 つにする（see や add は重ねたものではない）。
    if len(stem) >= 3 and stem[-1] == stem[-2] and stem[-1] not in _VOWELS:
        return stem[:-1]
    return None


def _unique(meanings: list[str]) -> list[str]:
    result: list[str] = []
    for meaning in meanings:
        if meaning not in result:
            result.append(meaning)
    return result
