import math
import re
import unicodedata
from urllib.parse import urlsplit

from backend.services.local_llm_url import is_local_llm_url
from core.constants import FEATURE_LEN
from core.labels import VOCABULARY

EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$")
LANGUAGES = {"en", "hi", "mr"}
ONBOARDING_STEPS = {"disability", "language", "dashboard", "complete"}
SETTINGS_KEYS = {
    "camera",
    "sensitivity",
    "text",
    "voice",
    "rate",
    "motion",
    "contrast",
    "send",
    "outLang",
    "calibrationDismissed",
    "llm_enabled",
    "llm_url",
    "auto_speak",
    "quick_phrase_append",
}


def validate_name(value):
    return isinstance(value, str) and 1 <= len(value.strip()) <= 60


def validate_email(value):
    return (
        isinstance(value, str)
        and len(value) <= 254
        and bool(EMAIL_RE.fullmatch(value.strip()))
    )


def validate_external_url(value):
    if (
        not isinstance(value, str)
        or not value
        or value != value.strip()
        or "\\" in value
        or any(ord(char) <= 32 or ord(char) == 127 for char in value)
    ):
        return False
    try:
        parsed = urlsplit(value)
        hostname = parsed.hostname
        port = parsed.port
        if hostname:
            hostname.encode("idna")
    except (UnicodeError, ValueError):
        return False
    return (
        parsed.scheme.lower() in {"http", "https"}
        and bool(hostname)
        and parsed.username is None
        and parsed.password is None
        and port != 0
    )


def validate_notes(value):
    return isinstance(value, str) and len(value) <= 500


def validate_languages(value):
    return (
        isinstance(value, list)
        and 1 <= len(value) <= 3
        and len(set(value)) == len(value)
        and all(isinstance(code, str) and code in LANGUAGES for code in value)
    )


def validate_onboarding_step(value):
    return isinstance(value, str) and value in ONBOARDING_STEPS


def validate_setting(key, value):
    if key not in SETTINGS_KEYS:
        return False
    if isinstance(value, str) and ("DROP TABLE" in value.upper() or ";" in value):
        return False
    if key == "camera":
        return isinstance(value, str) and len(value) <= 512
    if key == "sensitivity":
        return (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and 0 <= value <= 100
        )
    if key == "text":
        return (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and 0.75 <= value <= 2
        )
    if key == "voice":
        return isinstance(value, str) and len(value) <= 200
    if key == "rate":
        return (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and 0.5 <= value <= 2
        )
    if key in {"motion", "contrast", "send", "calibrationDismissed"}:
        return isinstance(value, bool)
    if key == "outLang":
        return isinstance(value, str) and value in LANGUAGES
    if key in {"llm_enabled", "auto_speak", "quick_phrase_append"}:
        return isinstance(value, bool)
    if key == "llm_url":
        return value == "" or is_local_llm_url(value)
    return False


def validate_phrase_text(value, maximum=100):
    return (
        isinstance(value, str)
        and 1 <= len(value.strip()) <= maximum
        and all(unicodedata.category(char) != "Cc" for char in value)
    )


def validate_speech_request(text, language, rate, maximum=300):
    return (
        validate_phrase_text(text, maximum)
        and isinstance(language, str)
        and language in LANGUAGES
        and isinstance(rate, (int, float))
        and not isinstance(rate, bool)
        and 0.5 <= rate <= 2.0
    )


def validate_record_label(value):
    return isinstance(value, str) and value in VOCABULARY


def validate_person_id(value):
    if value is None:
        return True
    return (
        isinstance(value, str)
        and 1 <= len(value) <= 20
        and all(char.isascii() and (char.isalnum() or char == "-") for char in value)
    )


def validate_recorder_landmarks(value):
    if not isinstance(value, list) or len(value) != FEATURE_LEN:
        return False
    return not any(
        isinstance(item, bool)
        or not isinstance(item, (int, float))
        or not math.isfinite(item)
        or not -5 <= item <= 5
        for item in value
    )
