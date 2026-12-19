import json
import os

from backend.bridge.validators import (
    LANGUAGES,
    validate_phrase_text,
    validate_speech_request,
)
from backend.config import (
    LLM_MAX_TOKENS,
    LLM_TEMPERATURE,
    LLM_TIMEOUT_SECONDS,
)
from backend.db.repositories.phrases_repo import (
    add_phrase,
    delete_phrase,
    list_phrases,
)
from backend.db.repositories.settings_repo import get_settings
from backend.db.repositories.users_repo import get_user
from backend.services.llm_client import LLMClient
from backend.services.local_llm_url import is_local_llm_url
from backend.services.sentence_rules import (
    build_sentence,
    get_quick_phrases,
)
from core.labels import VOCABULARY

PHRASE_LIMIT = 20
LLM_DEFAULT_URL = "http://127.0.0.1:1234"


def _error(code, message):
    return {"ok": False, "error": {"code": code, "message": message}}


class SentenceApi:
    def __init__(self, db, sessions, llm_client_factory=LLMClient, tts_service=None):
        self.db = db
        self.sessions = sessions
        self.llm_client_factory = llm_client_factory
        self.tts_service = tts_service

    def _session(self):
        return self.sessions.get()

    @staticmethod
    def _llm_config(settings):
        configured_url = settings.get("llm_url") or os.environ.get(
            "SIGNBRIDGE_LLM_URL",
            LLM_DEFAULT_URL,
        )
        enabled = settings.get("llm_enabled", False) is True
        if not is_local_llm_url(configured_url):
            return enabled, None
        return enabled, configured_url

    def build_sentence(self, words, options=None):
        session = self._session()
        if not session:
            return _error("NO_SESSION", "No active session.")
        if (
            not isinstance(words, list)
            or len(words) > 30
            or any(
                not isinstance(word, str) or word not in VOCABULARY for word in words
            )
        ):
            return _error("VALIDATION", "Use up to 30 words from the ISL vocabulary.")
        if options is None:
            options = {}
        if (
            not isinstance(options, dict)
            or set(options) - {"language", "useLlm"}
            or ("useLlm" in options and not isinstance(options["useLlm"], bool))
        ):
            return _error("VALIDATION", "Invalid sentence options.")
        language = options.get("language", "en")
        if not isinstance(language, str) or language not in LANGUAGES:
            return _error("VALIDATION", "Language must be en, hi, or mr.")
        rules_text = build_sentence(words, language)
        if not words:
            return {"ok": True, "data": {"text": "", "source": "rules"}}
        settings = get_settings(self.db, session["user_id"])
        enabled, url = self._llm_config(settings)
        use_llm = enabled and options.get("useLlm", True)
        if not use_llm:
            return {
                "ok": True,
                "data": {
                    "text": rules_text,
                    "source": "rules",
                    "fallback_reason": "disabled" if not enabled else "not_requested",
                },
            }
        if url is None:
            return {
                "ok": True,
                "data": {
                    "text": rules_text,
                    "source": "rules",
                    "fallback_reason": "invalid_url",
                },
            }
        client_kwargs = {"url": url}
        if self.llm_client_factory is LLMClient:
            client_kwargs["model_name"] = os.environ.get("SIGNBRIDGE_LLM_MODEL")
            client_kwargs["timeout"] = LLM_TIMEOUT_SECONDS
            client_kwargs["max_tokens"] = LLM_MAX_TOKENS
            client_kwargs["temperature"] = LLM_TEMPERATURE
            client_kwargs["timeout"] = LLM_TIMEOUT_SECONDS
            client_kwargs["max_tokens"] = LLM_MAX_TOKENS
            client_kwargs["temperature"] = LLM_TEMPERATURE
        polished, reason = self.llm_client_factory(**client_kwargs).polish(
            words,
            language,
            rules_text,
        )
        if polished is None:
            return {
                "ok": True,
                "data": {
                    "text": rules_text,
                    "source": "rules",
                    "fallback_reason": reason or "llm_unavailable",
                },
            }
        return {"ok": True, "data": {"text": polished, "source": "llm"}}

    def get_llm_status(self):
        session = self._session()
        if not session:
            return _error("NO_SESSION", "No active session.")
        settings = get_settings(self.db, session["user_id"])
        enabled, url = self._llm_config(settings)
        if url is None:
            return {"ok": True, "data": {"enabled": enabled, "reachable": False}}
        client_kwargs = {"url": url}
        if self.llm_client_factory is LLMClient:
            client_kwargs["model_name"] = os.environ.get("SIGNBRIDGE_LLM_MODEL")
        status = self.llm_client_factory(**client_kwargs).health_check(timeout=1.0)
        data = {"enabled": enabled, "reachable": bool(status["reachable"])}
        if status.get("model_name"):
            data["model_name"] = status["model_name"]
        return {"ok": True, "data": data}

    def recognize_letter(self, landmarks, handedness):
        session = self._session()
        if not session:
            return _error("NO_SESSION", "No active session.")
        if not isinstance(landmarks, list) or len(landmarks) != 63 or handedness not in {"Left", "Right"}:
            return _error("VALIDATION", "Invalid hand landmarks.")
        settings = get_settings(self.db, session["user_id"])
        enabled, url = self._llm_config(settings)
        if not enabled or url is None:
            return _error("MODEL_UNAVAILABLE", "Enable LM Studio in Settings and start its local server.")
        kwargs = {"url": url}
        if self.llm_client_factory is LLMClient:
            kwargs.update({"model_name": os.environ.get("SIGNBRIDGE_LLM_MODEL"), "timeout": LLM_TIMEOUT_SECONDS, "max_tokens": 16, "temperature": 0})
        letter, reason = self.llm_client_factory(**kwargs).recognize_letter(landmarks, handedness)
        if letter is None:
            return {"ok": True, "data": {"ready": False, "reason": reason or "ambiguous_pose"}}
        return {"ok": True, "data": {"ready": True, "letter": letter}}

    def generate_sentence_from_spelling(self, word, language):
        session = self._session()
        if not session:
            return _error("NO_SESSION", "No active session.")
        if (not isinstance(word, str) or not word.isascii() or not word.isalpha()
                or not 1 <= len(word) <= 32 or language not in LANGUAGES):
            return _error("VALIDATION", "Provide a spelled word and a supported output language.")
        settings = get_settings(self.db, session["user_id"])
        enabled, url = self._llm_config(settings)
        if not enabled or url is None:
            return _error("MODEL_UNAVAILABLE", "Enable LM Studio with a local server in Settings.")
        kwargs = {"url": url}
        if self.llm_client_factory is LLMClient:
            kwargs.update({
                "model_name": os.environ.get("SIGNBRIDGE_LLM_MODEL"),
                "timeout": LLM_TIMEOUT_SECONDS,
                "max_tokens": 80,
                "temperature": 0.2,
            })
        text, reason = self.llm_client_factory(**kwargs).sentence_from_spelling(
            word.upper(), language
        )
        if text is None:
            return _error("LLM_UNAVAILABLE", f"LM Studio could not compose a sentence ({reason or 'request_failed'}).")
        return {"ok": True, "data": {"text": text, "word": word.upper(), "source": "lm_studio"}}

    def get_phrases(self, language=None):
        session = self._session()
        if not session:
            return _error("NO_SESSION", "No active session.")
        if language is None:
            settings = get_settings(self.db, session["user_id"])
            language = settings.get("outLang")
            if not isinstance(language, str) or language not in LANGUAGES:
                user = get_user(self.db, session["user_id"])
                try:
                    preferred = json.loads(user["languages"]) if user else []
                except (json.JSONDecodeError, TypeError):
                    preferred = []
                language = (
                    preferred[0]
                    if isinstance(preferred, list)
                    and preferred
                    and isinstance(preferred[0], str)
                    and preferred[0] in LANGUAGES
                    else "en"
                )
        if not isinstance(language, str) or language not in LANGUAGES:
            return _error("VALIDATION", "Language must be en, hi, or mr.")
        return {
            "ok": True,
            "data": {
                "language": language,
                "defaults": get_quick_phrases(language),
                "custom": list_phrases(self.db, session["user_id"], language),
            },
        }

    def add_phrase(self, text, language):
        session = self._session()
        if not session:
            return _error("NO_SESSION", "No active session.")
        if (
            not validate_phrase_text(text)
            or not isinstance(language, str)
            or language not in LANGUAGES
        ):
            return _error(
                "VALIDATION", "Phrase must be 1–100 characters in a supported language."
            )
        phrase = add_phrase(
            self.db,
            session["user_id"],
            text.strip(),
            language,
            limit=PHRASE_LIMIT,
        )
        if phrase is None:
            return _error("PHRASE_LIMIT", "You can save up to 20 custom phrases.")
        return {"ok": True, "data": phrase}

    def delete_phrase(self, phrase_id):
        session = self._session()
        if not session:
            return _error("NO_SESSION", "No active session.")
        if (
            not isinstance(phrase_id, int)
            or isinstance(phrase_id, bool)
            or phrase_id < 1
        ):
            return _error("VALIDATION", "Invalid phrase id.")
        deleted = delete_phrase(self.db, session["user_id"], phrase_id)
        return {"ok": True, "data": {"deleted": deleted}}

    def speak(self, text, language, rate):
        session = self._session()
        if not session:
            return _error("NO_SESSION", "No active session."), None
        if not validate_speech_request(text, language, rate):
            return _error(
                "VALIDATION",
                "Speech requires 1–300 characters, a supported language, and a safe rate.",
            ), None
        if self.tts_service is None:
            return _error("UNAVAILABLE", "Speech is provided by the browser."), None
        error, future = self.tts_service.submit(text, language, rate)
        if error:
            return error, None
        return {"ok": True, "data": {"queued": True}}, future
