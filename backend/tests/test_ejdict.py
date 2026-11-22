"""英和辞書（app/services/ejdict.py）のテスト。同梱した実データを読む。"""

from app.services import ejdict


def test_data_loads_all_headwords() -> None:
    # EJDict（2dd9e71）は 45,366 行。綴り違いをそれぞれの見出しにすると 4 万 6 千を超える。
    assert len(ejdict._entries()) > 46000


def test_meanings_are_split_and_emphasis_removed() -> None:
    assert ejdict.japanese_meanings("hello") == [
        "(電話の応答で)もしもし;(あいさつ・呼びかけ・驚きの声などに用いて)こんにちは,やあ,おい,ちょっと,おや,まあ",
        "こんにちは(やあ,おいなど)という呼びかけ(あいさつ)",
    ]


def test_inflected_form_and_contraction() -> None:
    assert ejdict.japanese_meanings("ran") == ["runの過去形"]
    assert ejdict.japanese_meanings("i'm") == ["I amの短縮形"]


def test_spelling_variants_share_meanings() -> None:
    # EJDict は "color,colour" のように綴り違いを 1 行に並べる。どちらの綴りでも同じ意味を引ける。
    assert ejdict.japanese_meanings("colour") == ejdict.japanese_meanings("color")
    assert ejdict.japanese_meanings("colour")[0].startswith("〈C〉〈U〉色")


def test_same_as_reference_is_readable() -> None:
    assert ejdict.japanese_meanings("'em") == ["「them」と同じ"]


def test_duplicate_headwords_are_merged_without_repeats() -> None:
    # "dB" と "db" は小文字にすると同じ見出しになり、意味も同じ。同じ意味は 1 回だけ出す。
    assert ejdict.japanese_meanings("db") == ["decibel", "decibels"]


def test_meanings_are_limited() -> None:
    assert len(ejdict.japanese_meanings("life")) == ejdict.MAX_MEANINGS


def test_unknown_word_returns_empty_list() -> None:
    assert ejdict.japanese_meanings("qzxqzx") == []
