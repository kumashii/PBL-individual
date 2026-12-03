"""変化形の単語を元の形で引く処理（app/services/inflection.py）のテスト（issue #43）。

元の形の候補づくりと「〜した」への言い換えは、データに頼らずに確かめる。
英和辞書で引くところは、同梱の EJDict の実データで確かめる（実際の画面に出るものと同じにするため）。
"""

import pytest

from app.services import inflection
from app.services.inflection import ING, PAST, PLURAL, base_form_candidates, lookup_base_form, to_past


def _words(word: str) -> list[str]:
    return [candidate.word for candidate in base_form_candidates(word)]


# 元の形の候補


@pytest.mark.parametrize(
    ("word", "expected_first"),
    [
        ("friends", "friend"),
        ("dies", "die"),
        ("worked", "worke"),
        ("loved", "love"),
        ("working", "work"),
    ],
)
def test_candidates_try_shortest_change_first(word: str, expected_first: str) -> None:
    # -s / -d を外すだけの候補を先に試す。died を dy（-ied → -y）ではなく die にするため。
    assert _words(word)[0] == expected_first


def test_candidates_cover_each_rule() -> None:
    assert "study" in _words("studies")
    assert "watch" in _words("watches")
    assert "study" in _words("studied")
    assert "work" in _words("worked")
    assert "stop" in _words("stopped")
    assert "make" in _words("making")
    assert "run" in _words("running")


def test_candidates_have_inflection_names() -> None:
    assert {candidate.inflection for candidate in base_form_candidates("friends")} == {PLURAL}
    assert {candidate.inflection for candidate in base_form_candidates("stopped")} == {PAST}
    assert {candidate.inflection for candidate in base_form_candidates("running")} == {ING}


def test_candidates_do_not_undouble_vowels() -> None:
    # seeing の see を se にしない（ee は重ねた子音ではない）。
    assert "see" in _words("seeing")
    assert "se" not in _words("seeing")


@pytest.mark.parametrize("word", ["world's", "i'm", "café", "hello"])
def test_no_candidates_for_apostrophes_non_ascii_or_plain_words(word: str) -> None:
    assert base_form_candidates(word) == []


def test_candidates_skip_too_short_bases() -> None:
    # ted → te のような短すぎる元の形は、無関係の見出しに当たりやすいので候補にしない。
    assert all(len(word) >= inflection.MIN_BASE_LENGTH for word in _words("ted"))
    assert "t" not in _words("ted")


# 「〜した」への言い換え


@pytest.mark.parametrize(
    ("meaning", "expected"),
    [
        ("失敗する", "失敗した"),
        ("失敗する,しくじる;落第する", "失敗した,しくじる;落第した"),
        ("(…を)勉強する《+at(on)+名》", "(…を)勉強した《+at(on)+名》"),
        ("走る,駆ける", "走る,駆ける"),
        ("…するのが常だった", "…するのが常だった"),
        ("〈U〉仕事", "〈U〉仕事"),
    ],
)
def test_to_past_changes_only_suru(meaning: str, expected: str) -> None:
    assert to_past(meaning) == expected


# 英和辞書（実データ）で引く


def test_failed_uses_fail_in_past() -> None:
    found = lookup_base_form("failed")

    assert found is not None
    assert (found.base_form, found.inflection) == ("fail", PAST)
    assert found.meanings[0] == "失敗した,しくじる;落第した"


def test_friends_uses_friend_without_changing_meanings() -> None:
    found = lookup_base_form("friends")

    assert found is not None
    assert (found.base_form, found.inflection) == ("friend", PLURAL)
    assert found.meanings[0] == "〈C〉友人,友だち"


@pytest.mark.parametrize(
    ("word", "base_form"),
    [("studied", "study"), ("stopped", "stop"), ("making", "make"), ("running", "run"), ("died", "die"), ("goes", "go")],
)
def test_finds_base_forms_in_dictionary(word: str, base_form: str) -> None:
    found = lookup_base_form(word)

    assert found is not None
    assert found.base_form == base_form


def test_verb_forms_show_verb_meanings_first() -> None:
    # work は名詞の意味（仕事、作品…）が先に並ぶ。worked では動詞の意味（働く）を先に出す。
    found = lookup_base_form("worked")

    assert found is not None
    assert found.meanings[0].startswith("働く,仕事をした")
    assert not any(meaning.startswith("〈U〉") for meaning in found.meanings)


def test_ing_form_does_not_change_to_past() -> None:
    found = lookup_base_form("working")

    assert found is not None
    assert found.meanings[0].startswith("働く,仕事をする")


def test_meanings_are_limited() -> None:
    found = lookup_base_form("worked")

    assert found is not None
    assert len(found.meanings) <= inflection.ejdict.MAX_MEANINGS


def test_unknown_word_returns_none() -> None:
    assert lookup_base_form("qzxqzed") is None
