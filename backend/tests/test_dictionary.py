"""単語の意味取得（GET /api/dictionary）と辞書サービスのテスト。辞書 API へは接続しない。

英和辞書（app.services.ejdict）は、テストごとに決めた中身に差し替える。実データのテストは test_ejdict.py。
"""

import pytest
import requests

from app.services import dictionary, ejdict
from app.services.dictionary import (
    DictionaryEntry,
    DictionaryUnavailable,
    InvalidWord,
    Meaning,
    WordNotFound,
    lookup,
    normalize_word,
    parse_entries,
)

# Free Dictionary API が hello に返す応答を、テストに要る部分だけに縮めたもの（2026-11-22 に確認した形）。
HELLO_PAYLOAD = [
    {
        "word": "hello",
        "phonetics": [
            {"audio": "https://example.invalid/hello-au.mp3"},
            {"text": "/həˈləʊ/", "audio": ""},
            {"text": "/həˈloʊ/", "audio": ""},
        ],
        "meanings": [
            {
                "partOfSpeech": "noun",
                "definitions": [{"definition": '"Hello!" or an equivalent greeting.'}],
            },
            {
                "partOfSpeech": "interjection",
                "definitions": [
                    {"definition": "A greeting said when meeting someone."},
                    {"definition": "A greeting used when answering the telephone."},
                    {"definition": "A call for response if it is not clear if anyone is present."},
                    {"definition": "Used sarcastically."},
                ],
            },
        ],
    }
]


class FakeResponse:
    def __init__(self, status_code: int, payload: object = None, invalid_json: bool = False) -> None:
        self.status_code = status_code
        self._payload = payload
        self._invalid_json = invalid_json

    def json(self) -> object:
        if self._invalid_json:
            raise ValueError("not json")
        return self._payload


@pytest.fixture(autouse=True)
def japanese(monkeypatch: pytest.MonkeyPatch) -> dict[str, list[str]]:
    """英和辞書の差し替え。既定は空（どの語も載っていない）で、英英辞書だけの動きを確かめる。

    変化形の引き直し（app.services.inflection）は all_meanings を使うので、そちらも同じ表に差し替える。
    """
    table: dict[str, list[str]] = {}
    monkeypatch.setattr(ejdict, "japanese_meanings", lambda word: list(table.get(word, [])))
    monkeypatch.setattr(ejdict, "all_meanings", lambda word: list(table.get(word, [])))
    return table


@pytest.fixture
def fake_get(monkeypatch: pytest.MonkeyPatch):
    """requests.get を差し替え、呼ばれた URL と timeout を記録する。"""
    calls: list[dict[str, object]] = []

    def install(result: FakeResponse | Exception) -> list[dict[str, object]]:
        def get(url: str, timeout: float) -> FakeResponse:
            calls.append({"url": url, "timeout": timeout})
            if isinstance(result, Exception):
                raise result
            return result

        monkeypatch.setattr(dictionary.requests, "get", get)
        return calls

    return install


# normalize_word


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("hello", "hello"),
        ("Hello", "hello"),
        ("  WORLD  ", "world"),
        ("care!", "care"),
        ('"Hello,', "hello"),
        ("I'm", "i'm"),
        ("don’t", "don't"),
        ("'quoted'", "quoted"),
    ],
)
def test_normalize_word_lowercases_and_strips_edge_punctuation(raw: str, expected: str) -> None:
    assert normalize_word(raw) == expected


@pytest.mark.parametrize("raw", ["", "   ", "!!", "2026", "hello world", "co-op", "日本語", "a" * 65])
def test_normalize_word_rejects_non_words(raw: str) -> None:
    with pytest.raises(InvalidWord):
        normalize_word(raw)


def test_normalize_word_messages_distinguish_empty_and_non_letters() -> None:
    with pytest.raises(InvalidWord, match="指定してください"):
        normalize_word("  ")
    with pytest.raises(InvalidWord, match="英字"):
        normalize_word("2026")


# parse_entries


def test_parse_entries_takes_first_phonetic_text_and_limits_definitions() -> None:
    entry = parse_entries("hello", HELLO_PAYLOAD)

    # 見出しに phonetic が無いので、phonetics の中で最初に文字のあるものを使う。
    assert entry.pronunciation == "/həˈləʊ/"
    assert [meaning.part_of_speech for meaning in entry.meanings] == ["noun", "interjection"]
    assert entry.meanings[1].definitions == [
        "A greeting said when meeting someone.",
        "A greeting used when answering the telephone.",
        "A call for response if it is not clear if anyone is present.",
    ]


def test_parse_entries_merges_same_part_of_speech_across_entries() -> None:
    payload = [
        {"phonetic": "/bæŋk/", "meanings": [{"partOfSpeech": "noun", "definitions": [{"definition": "A river edge."}]}]},
        {
            "phonetic": "/bæŋk2/",
            "meanings": [
                {"partOfSpeech": "noun", "definitions": [{"definition": "A financial institution."}]},
                {"partOfSpeech": "verb", "definitions": [{"definition": "To deposit money."}]},
            ],
        },
    ]

    entry = parse_entries("bank", payload)

    assert entry == DictionaryEntry(
        word="bank",
        pronunciation="/bæŋk/",
        meanings=[
            Meaning(part_of_speech="noun", definitions=["A river edge.", "A financial institution."]),
            Meaning(part_of_speech="verb", definitions=["To deposit money."]),
        ],
    )


def test_parse_entries_without_pronunciation_returns_none() -> None:
    payload = [{"meanings": [{"partOfSpeech": "noun", "definitions": [{"definition": "Something."}]}]}]

    assert parse_entries("thing", payload).pronunciation is None


# lookup


def test_lookup_calls_dictionary_api_with_timeout(fake_get) -> None:
    calls = fake_get(FakeResponse(200, HELLO_PAYLOAD))

    entry = lookup("hello")

    assert entry.word == "hello"
    assert calls == [
        {"url": "https://api.dictionaryapi.dev/api/v2/entries/en/hello", "timeout": 5},
    ]


def test_lookup_quotes_apostrophe_in_url(fake_get) -> None:
    calls = fake_get(FakeResponse(200, HELLO_PAYLOAD))

    lookup("i'm")

    assert calls[0]["url"] == "https://api.dictionaryapi.dev/api/v2/entries/en/i%27m"


def test_lookup_not_found(fake_get) -> None:
    fake_get(FakeResponse(404, {"title": "No Definitions Found"}))

    with pytest.raises(WordNotFound):
        lookup("qzxqzx")


def test_lookup_retries_without_possessive_s(monkeypatch: pytest.MonkeyPatch) -> None:
    urls: list[str] = []

    def get(url: str, timeout: float) -> FakeResponse:
        urls.append(url)
        return FakeResponse(404, {}) if url.endswith("%27s") else FakeResponse(200, HELLO_PAYLOAD)

    monkeypatch.setattr(dictionary.requests, "get", get)

    entry = lookup("world's")

    assert entry.word == "world"
    assert [url.rsplit("/", 1)[1] for url in urls] == ["world%27s", "world"]


def test_lookup_without_possessive_s_does_not_retry(fake_get) -> None:
    calls = fake_get(FakeResponse(404, {}))

    with pytest.raises(WordNotFound):
        lookup("i'm")

    assert len(calls) == 1


def test_lookup_empty_meanings_is_not_found(fake_get) -> None:
    fake_get(FakeResponse(200, [{"word": "x", "meanings": []}]))

    with pytest.raises(WordNotFound):
        lookup("x")


@pytest.mark.parametrize(
    "result",
    [
        requests.Timeout("slow"),
        requests.ConnectionError("down"),
        FakeResponse(429, {}),
        FakeResponse(500, {}),
        FakeResponse(200, invalid_json=True),
        FakeResponse(200, {"unexpected": "object"}),
    ],
)
def test_lookup_unavailable(fake_get, result: FakeResponse | Exception) -> None:
    fake_get(result)

    with pytest.raises(DictionaryUnavailable):
        lookup("hello")


# lookup（英和辞書と合わせる）


def test_lookup_adds_japanese_meanings(fake_get, japanese: dict[str, list[str]]) -> None:
    japanese["hello"] = ["もしもし", "こんにちは"]
    fake_get(FakeResponse(200, HELLO_PAYLOAD))

    entry = lookup("hello")

    assert entry.japanese_meanings == ["もしもし", "こんにちは"]
    assert entry.pronunciation == "/həˈləʊ/"
    assert entry.meanings[0].part_of_speech == "noun"


def test_lookup_japanese_only_when_english_not_found(fake_get, japanese: dict[str, list[str]]) -> None:
    japanese["gonna"] = ["going toの短縮形"]
    fake_get(FakeResponse(404, {}))

    entry = lookup("gonna")

    assert entry == DictionaryEntry(word="gonna", pronunciation=None, meanings=[], japanese_meanings=["going toの短縮形"])


def test_lookup_japanese_survives_english_outage(fake_get, japanese: dict[str, list[str]]) -> None:
    # 英英辞書につながらなくても、日本語の意味があれば発音記号なしで返す。
    japanese["hello"] = ["こんにちは"]
    fake_get(requests.Timeout("slow"))

    entry = lookup("hello")

    assert entry.japanese_meanings == ["こんにちは"]
    assert entry.pronunciation is None


def test_lookup_retries_possessive_s_for_japanese(fake_get, japanese: dict[str, list[str]]) -> None:
    japanese["world"] = ["世界"]
    calls = fake_get(FakeResponse(404, {}))

    entry = lookup("world's")

    assert entry.word == "world"
    assert entry.japanese_meanings == ["世界"]
    assert [call["url"].rsplit("/", 1)[1] for call in calls] == ["world%27s", "world"]


def test_lookup_possessive_s_finds_japanese_during_english_outage(fake_get, japanese: dict[str, list[str]]) -> None:
    # 英英辞書が落ちていても、's を外した語が英和辞書にあれば日本語の意味を返す。英英辞書は 2 回目を呼ばない。
    japanese["world"] = ["世界"]
    calls = fake_get(requests.Timeout("slow"))

    entry = lookup("world's")

    assert entry == DictionaryEntry(word="world", pronunciation=None, meanings=[], japanese_meanings=["世界"])
    assert len(calls) == 1


def test_lookup_possessive_s_outage_without_japanese_is_unavailable(fake_get) -> None:
    calls = fake_get(requests.Timeout("slow"))

    with pytest.raises(DictionaryUnavailable):
        lookup("world's")

    assert len(calls) == 1


def test_lookup_does_not_retry_when_japanese_found(fake_get, japanese: dict[str, list[str]]) -> None:
    # 's 付きのまま英和辞書に載っていれば、その語の結果を返す（引き直さない）。
    japanese["one's"] = ["oneの所有格"]
    calls = fake_get(FakeResponse(404, {}))

    entry = lookup("one's")

    assert entry.word == "one's"
    assert len(calls) == 1


# GET /api/dictionary


def test_get_dictionary_returns_entry(client, fake_get) -> None:
    calls = fake_get(FakeResponse(200, HELLO_PAYLOAD))

    response = client.get("/api/dictionary", params={"word": "Hello,"})

    assert response.status_code == 200
    body = response.json()
    assert body["word"] == "hello"
    assert body["pronunciation"] == "/həˈləʊ/"
    assert body["meanings"][0] == {
        "part_of_speech": "noun",
        "definitions": ['"Hello!" or an equivalent greeting.'],
    }
    assert len(body["meanings"][1]["definitions"]) == 3
    assert body["japanese_meanings"] == []
    # 整形してから辞書を引く。
    assert calls[0]["url"].endswith("/hello")


def test_get_dictionary_word_not_found(client, fake_get) -> None:
    fake_get(FakeResponse(404, {}))

    response = client.get("/api/dictionary", params={"word": "qzxqzx"})

    assert response.status_code == 404
    assert response.json() == {
        "error": {
            "code": "WORD_NOT_FOUND",
            "message": "「qzxqzx」の意味は辞書に見つかりませんでした。",
            "details": {},
        }
    }


def test_get_dictionary_external_api_error(client, fake_get) -> None:
    fake_get(requests.Timeout("slow"))

    response = client.get("/api/dictionary", params={"word": "hello"})

    assert response.status_code == 502
    assert response.json()["error"]["code"] == "EXTERNAL_API_ERROR"
    assert response.json()["error"]["message"]


@pytest.mark.parametrize("params", [{}, {"word": ""}, {"word": "123"}, {"word": "x" * 101}])
def test_get_dictionary_invalid_word_does_not_call_api(client, fake_get, params: dict[str, str]) -> None:
    calls = fake_get(FakeResponse(200, HELLO_PAYLOAD))

    response = client.get("/api/dictionary", params=params)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_REQUEST"
    assert calls == []


def test_get_dictionary_uses_configured_base_url(client, fake_get, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = fake_get(FakeResponse(200, HELLO_PAYLOAD))
    monkeypatch.setattr(
        dictionary,
        "get_settings",
        lambda: type("S", (), {"dictionary_api_base_url": "https://dict.example.invalid/v2/"})(),
    )

    client.get("/api/dictionary", params={"word": "hello"})

    assert calls[0]["url"] == "https://dict.example.invalid/v2/hello"


def test_get_dictionary_returns_japanese_meanings(client, fake_get, japanese: dict[str, list[str]]) -> None:
    japanese["hello"] = ["もしもし", "こんにちは"]
    fake_get(FakeResponse(200, HELLO_PAYLOAD))

    response = client.get("/api/dictionary", params={"word": "Hello"})

    assert response.status_code == 200
    assert response.json()["japanese_meanings"] == ["もしもし", "こんにちは"]
    assert response.json()["pronunciation"] == "/həˈləʊ/"


def test_get_dictionary_japanese_when_english_unavailable(client, fake_get, japanese: dict[str, list[str]]) -> None:
    japanese["hello"] = ["こんにちは"]
    fake_get(requests.Timeout("slow"))

    response = client.get("/api/dictionary", params={"word": "hello"})

    assert response.status_code == 200
    assert response.json() == {
        "word": "hello",
        "pronunciation": None,
        "meanings": [],
        "japanese_meanings": ["こんにちは"],
        "base_form": None,
        "inflection": None,
    }


# 変化形（issue #43）


def test_lookup_inflected_word_uses_base_form_japanese(fake_get, japanese: dict[str, list[str]]) -> None:
    japanese["fail"] = ["失敗する,しくじる"]
    calls = fake_get(FakeResponse(404, {}))

    entry = lookup("failed")

    assert entry == DictionaryEntry(
        word="failed",
        pronunciation=None,
        meanings=[],
        japanese_meanings=["失敗した,しくじる"],
        base_form="fail",
        inflection="過去形・過去分詞",
    )
    # 発音と英語の語釈は、押した語のまま引く（fail の発音は failed の発音ではないため）。
    assert [call["url"] for call in calls] == ["https://api.dictionaryapi.dev/api/v2/entries/en/failed"]


def test_lookup_inflected_word_keeps_english_of_clicked_word(fake_get, japanese: dict[str, list[str]]) -> None:
    japanese["friend"] = ["友人"]
    fake_get(FakeResponse(200, HELLO_PAYLOAD))

    entry = lookup("friends")

    assert entry.word == "friends"
    assert entry.pronunciation == "/həˈləʊ/"
    assert entry.japanese_meanings == ["友人"]
    assert (entry.base_form, entry.inflection) == ("friend", "複数形・3人称単数")


def test_lookup_inflected_word_survives_english_outage(fake_get, japanese: dict[str, list[str]]) -> None:
    japanese["work"] = ["働く"]
    fake_get(requests.Timeout("slow"))

    entry = lookup("working")

    assert entry.japanese_meanings == ["働く"]
    assert (entry.base_form, entry.inflection) == ("work", "-ing形")


def test_lookup_word_in_dictionary_is_not_inflected(fake_get, japanese: dict[str, list[str]]) -> None:
    # そのままの形で英和辞書に載っていれば、元の形では引き直さない（used は「使い古しの」などが載っている）。
    japanese["used"] = ["使い古しの"]
    japanese["use"] = ["使う"]
    fake_get(FakeResponse(404, {}))

    entry = lookup("used")

    assert entry.japanese_meanings == ["使い古しの"]
    assert entry.base_form is None
    assert entry.inflection is None


def test_lookup_inflected_word_without_base_form_is_not_found(fake_get) -> None:
    fake_get(FakeResponse(404, {}))

    with pytest.raises(WordNotFound):
        lookup("qzxqzed")


def test_get_dictionary_returns_base_form(client, fake_get, japanese: dict[str, list[str]]) -> None:
    japanese["fail"] = ["失敗する"]
    fake_get(FakeResponse(404, {}))

    response = client.get("/api/dictionary", params={"word": "Failed,"})

    assert response.status_code == 200
    assert response.json() == {
        "word": "failed",
        "pronunciation": None,
        "meanings": [],
        "japanese_meanings": ["失敗した"],
        "base_form": "fail",
        "inflection": "過去形・過去分詞",
    }

