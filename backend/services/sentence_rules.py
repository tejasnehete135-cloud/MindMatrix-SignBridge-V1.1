import json
from functools import lru_cache

from backend.infra.paths import resource_path

I18N_PATH = resource_path("backend", "services", "i18n_phrases.json")
LANGUAGES = {"en", "hi", "mr"}


@lru_cache(maxsize=1)
def phrase_data():
    return json.loads(I18N_PATH.read_text(encoding="utf-8"))


def vocabulary_words(words):
    if not isinstance(words, list):
        raise TypeError("words must be a list.")
    if any(not isinstance(word, str) for word in words):
        raise TypeError("Each word must be a string.")
    return words


def collapse_duplicates(words):
    result = []
    for word in words:
        if not result or result[-1].casefold() != word.casefold():
            result.append(word)
    return result


def translate_word(word, language):
    entry = phrase_data()["labels"].get(word)
    if not entry:
        return word
    translation = entry.get(language)
    return translation["text"] if translation else word


def translate_words(words, language):
    return [translate_word(word, language) for word in collapse_duplicates(words)]


def build_sentence(words: list[str], language: str) -> str:
    if language not in LANGUAGES:
        raise ValueError("language must be en, hi, or mr.")
    clean_words = collapse_duplicates(vocabulary_words(words))
    if not clean_words:
        return ""
    for rule in phrase_data()["rules"]:
        if clean_words == rule["words"]:
            return rule["outputs"][language]["text"]
    translated = [translate_word(word, language) for word in clean_words]
    sentence = " ".join(translated)
    return sentence[:1].upper() + sentence[1:]


def get_quick_phrases(language):
    if language not in LANGUAGES:
        raise ValueError("language must be en, hi, or mr.")
    return list(phrase_data()["quick_phrases"][language])


def get_label_translations():
    return phrase_data()["labels"]


def get_rule_translations():
    return phrase_data()["rules"]
