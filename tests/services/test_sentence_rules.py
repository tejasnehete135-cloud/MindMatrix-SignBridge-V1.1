import pytest

from backend.services.sentence_rules import build_sentence, get_quick_phrases


@pytest.mark.parametrize(
    ("words", "language", "expected"),
    [
        (["Help"], "en", "I need help."),
        (["Help"], "hi", "मुझे मदद चाहिए।"),
        (["Help"], "mr", "मला मदत हवी आहे."),
        (["Water"], "en", "Water"),
        (["Water"], "hi", "पानी"),
        (["Water"], "mr", "पाणी"),
        (["Hello", "Thank you"], "en", "Hello Thank you"),
        (["Yes", "No"], "hi", "हाँ नहीं"),
    ],
)
def test_rule_and_translation_outputs(words, language, expected):
    assert build_sentence(words, language) == expected


def test_empty_unknown_and_immediate_duplicate_words():
    assert build_sentence([], "en") == ""
    assert build_sentence(["Water", "Water", "Food"], "en") == "Water Food"
    assert build_sentence(["unknown", "unknown", "token"], "en") == "Unknown token"


def test_unknown_words_are_not_invented_and_language_is_required():
    assert build_sentence(["Water", "unlisted"], "en") == "Water unlisted"
    with pytest.raises(ValueError, match="language"):
        build_sentence(["Water"], "fr")


@pytest.mark.parametrize("language", ["en", "hi", "mr"])
def test_quick_phrases_exist_for_each_language(language):
    phrases = get_quick_phrases(language)
    assert len(phrases) == 6
    assert all(phrase["text"] for phrase in phrases)
