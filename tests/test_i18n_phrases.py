from backend.services.sentence_rules import (
    get_label_translations,
    get_quick_phrases,
    get_rule_translations,
)
from core.labels import VOCABULARY


def test_each_vocabulary_label_and_rule_has_all_supported_languages():
    translations = get_label_translations()
    assert list(translations) == VOCABULARY
    for label in VOCABULARY:
        assert set(translations[label]) == {"en", "hi", "mr"}
        assert all(
            isinstance(translations[label][language]["text"], str)
            and isinstance(translations[label][language]["review"], bool)
            for language in ("en", "hi", "mr")
        )

    for rule in get_rule_translations():
        assert set(rule["outputs"]) == {"en", "hi", "mr"}
        assert all(
            isinstance(rule["outputs"][language]["review"], bool)
            for language in ("en", "hi", "mr")
        )


def test_translations_needing_native_review_are_marked():
    translations = get_label_translations()
    review_items = {
        f"label:{label}:{language}"
        for label, languages in translations.items()
        for language, value in languages.items()
        if value["review"]
    }
    review_items.update(
        f"rule:{index}:{language}"
        for index, rule in enumerate(get_rule_translations())
        for language, value in rule["outputs"].items()
        if value["review"]
    )
    review_items.update(
        f"quick_phrase:{language}:{index}"
        for language in ("en", "hi", "mr")
        for index, phrase in enumerate(get_quick_phrases(language))
        if phrase["review"]
    )
    expected_reviews = {
        f"label:{label}:{language}"
        for label in translations
        for language in ("hi", "mr")
    }
    expected_reviews.update(
        f"rule:{index}:{language}"
        for index in range(len(get_rule_translations()))
        for language in ("hi", "mr")
    )
    expected_reviews.update(
        f"quick_phrase:{language}:{index}"
        for language in ("hi", "mr")
        for index in range(len(get_quick_phrases(language)))
    )
    assert review_items == expected_reviews
    assert len(review_items) == 34
    assert not any(phrase["review"] for phrase in get_quick_phrases("en"))
    assert all(
        phrase["review"]
        for language in ("hi", "mr")
        for phrase in get_quick_phrases(language)
    )
    assert (
        len(get_quick_phrases("en"))
        == len(get_quick_phrases("hi"))
        == len(get_quick_phrases("mr"))
    )
