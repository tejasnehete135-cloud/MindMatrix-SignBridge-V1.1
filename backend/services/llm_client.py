import json
import re
import socket
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.request import (
    HTTPRedirectHandler,
    ProxyHandler,
    Request,
    build_opener,
)

from backend.services.local_llm_url import llm_endpoint
from backend.services.sentence_rules import translate_words
from core.features import normalize_landmarks

SYSTEM_PROMPT = (
    "You are a sentence-polishing assistant for Indian Sign Language communication. "
    "Use only the supplied recognized words as authoritative meaning. Never claim "
    "to recognize signs or invent missing facts, names, numbers, requests, desires, "
    "or intent. Improve basic grammar and punctuation only, preserve the intended "
    "meaning and language, and do not translate unless the supplied language says "
    "to do so. If meaningful polishing is not possible, return the safest equivalent "
    "wording. Reply with one plain sentence only, with no explanation, markdown, "
    "quotes, hidden reasoning, or <think> blocks."
)
LANGUAGE_NAMES = {"en": "English", "hi": "Hindi", "mr": "Marathi"}
GRAMMAR_TOKENS = {
    "en": {
        "a",
        "an",
        "the",
        "and",
        "or",
        "but",
        "of",
        "to",
        "in",
        "on",
        "at",
        "with",
        "for",
        "from",
    },
    "hi": {"और", "का", "की", "के", "को", "में", "है", "हैं"},
    "mr": {"आणि", "चा", "ची", "चे", "ला", "मध्ये", "आहे", "आहेत"},
}
TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)
MAX_RESPONSE_BYTES = 65536


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, file_pointer, code, message, headers, new_url):
        return None


class LLMClient:
    def __init__(
        self,
        url=None,
        timeout=4.0,
        model_name=None,
        max_tokens=60,
        temperature=0.1,
    ):
        self.url = url or "http://127.0.0.1:1234"
        self.timeout = float(timeout)
        self.model_name = model_name
        self.max_tokens = min(256, max(16, int(max_tokens)))
        self.temperature = min(1.0, max(0.0, float(temperature)))

    @staticmethod
    def _request_json(url, *, data=None, timeout=1.0, deadline=None):
        headers = {"Accept": "application/json"}
        method = "GET"
        if data is not None:
            headers["Content-Type"] = "application/json"
            method = "POST"
        request = Request(url, data=data, headers=headers, method=method)
        opener = build_opener(ProxyHandler({}), _NoRedirect())
        deadline = deadline or time.monotonic() + timeout
        response_holder = {"response": None}
        expired = threading.Event()

        def close_response():
            expired.set()
            response = response_holder["response"]
            if response:
                response.close()

        timer = threading.Timer(max(0, deadline - time.monotonic()), close_response)
        timer.daemon = True
        timer.start()
        try:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return None, "timeout"
            with opener.open(request, timeout=remaining) as response:
                response_holder["response"] = response
                if expired.is_set() or time.monotonic() >= deadline:
                    return None, "timeout"
                if response.status != 200:
                    return None, "http_error"
                raw = response.read(MAX_RESPONSE_BYTES + 1)
            if expired.is_set() or time.monotonic() > deadline:
                return None, "timeout"
        except (OSError, ValueError):
            if expired.is_set() or time.monotonic() >= deadline:
                return None, "timeout"
            raise
        finally:
            timer.cancel()
        if len(raw) > MAX_RESPONSE_BYTES:
            return None, "response_too_large"
        try:
            return json.loads(raw.decode("utf-8")), None
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None, "invalid_json"

    @staticmethod
    def _failure_reason(error):
        if isinstance(error, (TimeoutError, socket.timeout)):
            return "timeout"
        if isinstance(error, HTTPError):
            return "http_error"
        if isinstance(error, URLError):
            if isinstance(error.reason, (TimeoutError, socket.timeout)):
                return "timeout"
            return "connection_error"
        return "request_error"

    def health_check(self, timeout=1.0):
        try:
            url = llm_endpoint(self.url, "/v1/models")
            data, reason = self._request_json(
                url,
                timeout=timeout,
                deadline=time.monotonic() + timeout,
            )
        except (OSError, ValueError, HTTPError, URLError) as exc:
            return {"reachable": False, "reason": self._failure_reason(exc)}
        if reason or not isinstance(data, dict):
            return {"reachable": False, "reason": reason or "invalid_response"}
        models = data.get("data")
        model_name = None
        if isinstance(models, list):
            available = [
                model["id"][:128]
                for model in models
                if isinstance(model, dict) and isinstance(model.get("id"), str)
            ]
            if self.model_name and self.model_name in available:
                model_name = self.model_name
            elif not self.model_name and available:
                model_name = available[0]
        result = {"reachable": True}
        if model_name:
            result["model_name"] = model_name
        return result

    def _available_chat_model(self, deadline):
        try:
            data, reason = self._request_json(
                llm_endpoint(self.url, "/v1/models"),
                timeout=max(0.01, deadline - time.monotonic()),
                deadline=deadline,
            )
        except (OSError, ValueError, HTTPError, URLError) as exc:
            return None, self._failure_reason(exc)
        if reason or not isinstance(data, dict):
            return None, reason or "invalid_response"
        models = data.get("data")
        available = [
            item["id"] for item in models or []
            if isinstance(item, dict) and isinstance(item.get("id"), str) and item["id"]
        ]
        if self.model_name:
            return (self.model_name, None) if self.model_name in available else (None, "model_unavailable")
        return (available[0], None) if available else (None, "model_unavailable")

    def recognize_letter(self, landmarks, handedness):
        """Return one cautious ISL alphabet guess from a single hand pose."""
        if (
            handedness not in {"Left", "Right"}
            or not isinstance(landmarks, list)
            or len(landmarks) != 63
        ):
            return None, "invalid_landmarks"
        try:
            values = normalize_landmarks(landmarks, handedness).tolist()
        except (TypeError, ValueError, OverflowError):
            return None, "invalid_landmarks"
        if any(not (-5 <= value <= 5) for value in values):
            return None, "invalid_landmarks"
        prompt = (
            "Classify this one static Indian Sign Language alphabet hand pose. "
            "Coordinates are wrist-origin and scale-normalized MediaPipe 21 "
            "landmarks in x,y,z order. This is an experimental guess, not a "
            "validated recognition result. Return exactly one uppercase letter "
            "A-Z, or ? if uncertain. Do not return a word or explanation.\n"
            f"Handedness: {handedness}\nLandmarks: "
            + ",".join(f"{value:.3f}" for value in values)
        )
        deadline = time.monotonic() + self.timeout
        model_name, reason = self._available_chat_model(deadline)
        if not model_name:
            return None, reason
        body = json.dumps({
            "model": model_name,
            "messages": [
                {"role": "system", "content": "You classify a single hand pose. Output only A through Z or ?. Never guess when uncertain."},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0,
            "max_tokens": 8,
            "stream": False,
        }).encode("utf-8")
        try:
            result, reason = self._request_json(
                llm_endpoint(self.url, "/v1/chat/completions"),
                data=body,
                timeout=max(0.01, deadline - time.monotonic()),
                deadline=deadline,
            )
        except (OSError, ValueError, HTTPError, URLError) as exc:
            return None, self._failure_reason(exc)
        if reason or not isinstance(result, dict):
            return None, reason or "invalid_response"
        try:
            content = result["choices"][0]["message"]["content"]
            if isinstance(content, list):
                content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
            letter = content.strip().upper() if isinstance(content, str) else ""
        except (KeyError, IndexError, TypeError, AttributeError):
            return None, "empty_reply"
        match = re.fullmatch(r"(?:LETTER\s*[:=-]?\s*)?([A-Z?])(?:\s*\([^)]*\))?", letter)
        if not match or match.group(1) == "?":
            return None, "ambiguous_pose"
        return match.group(1), None

    def sentence_from_spelling(self, word, language):
        """Turn a user-reviewed spelled word into one short sentence suggestion."""
        if (not isinstance(word, str) or not re.fullmatch(r"[A-Za-z]{1,32}", word)
                or language not in LANGUAGE_NAMES):
            return None, "invalid_input"
        language_name = LANGUAGE_NAMES[language]
        deadline = time.monotonic() + self.timeout
        model_name, reason = self._available_chat_model(deadline)
        if not model_name:
            return None, reason
        prompt = (
            f"The user spelled the English word {word!r} with ISL alphabet signs. "
            f"Write one short, natural sentence in {language_name} expressing "
            "that word as the user's message. Treat the supplied spelling as the "
            "only authoritative content; do not invent personal details or extra "
            "facts. Return plain text only, one sentence, no quotes or markdown. "
            f"Keep the exact word {word} in the sentence."
        )
        body = json.dumps({
            "model": model_name,
            "messages": [
                {"role": "system", "content": "You help compose concise messages from user-provided spelled words. Follow the requested output language and do not add facts."},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.2,
            "max_tokens": 80,
            "stream": False,
        }).encode("utf-8")
        try:
            result, reason = self._request_json(
                llm_endpoint(self.url, "/v1/chat/completions"),
                data=body,
                timeout=max(0.01, deadline - time.monotonic()),
                deadline=deadline,
            )
        except (OSError, ValueError, HTTPError, URLError) as exc:
            return None, self._failure_reason(exc)
        if reason or not isinstance(result, dict):
            return None, reason or "invalid_response"
        try:
            content = result["choices"][0]["message"]["content"]
            if isinstance(content, list):
                content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
            text = self.clean_reply(content)
        except (KeyError, IndexError, TypeError, AttributeError):
            return None, "empty_reply"
        if (not text or len(text) > 240 or "\n" in text
                or not re.search(rf"(?<![A-Za-z]){re.escape(word)}(?![A-Za-z])", text, re.IGNORECASE)
                or re.search(r"[`*_<>]", text)):
            return None, "invalid_reply"
        return text, None

    @staticmethod
    def _tokens(text):
        return [token.casefold() for token in TOKEN_RE.findall(text)]

    @staticmethod
    def clean_reply(reply):
        if not isinstance(reply, str):
            return ""
        candidate = re.sub(
            r"<think>.*?</think>",
            "",
            reply,
            flags=re.IGNORECASE | re.DOTALL,
        )
        candidate = re.sub(
            r"<think>.*\Z",
            "",
            candidate,
            flags=re.IGNORECASE | re.DOTALL,
        )
        candidate = re.sub(
            r"</?think>",
            "",
            candidate,
            flags=re.IGNORECASE,
        )
        return candidate.strip()

    @classmethod
    def validate_reply(cls, reply, words, language, rules_sentence):
        if not isinstance(reply, str):
            return False
        candidate = cls.clean_reply(reply)
        if not candidate or len(candidate) > max(
            32, int(len(rules_sentence) * 1.5) + 8
        ):
            return False
        if any(char in candidate for char in "\r\n\"'“”‘’*_#>`"):
            return False
        if language == "en" and not re.fullmatch(r"[A-Za-z0-9 .,!?;:\-]+", candidate):
            return False
        if language in {"hi", "mr"} and not re.fullmatch(
            r"[\u0900-\u097f .,!?;:\-\u0964\u0965]+",
            candidate,
        ):
            return False
        input_tokens = set(cls._tokens(" ".join(translate_words(words, language))))
        base_tokens = set(cls._tokens(rules_sentence))
        grammar = GRAMMAR_TOKENS[language]
        candidate_tokens = cls._tokens(candidate)
        if not candidate_tokens:
            return False
        allowed = input_tokens | base_tokens | grammar
        if any(token not in allowed for token in candidate_tokens):
            return False
        meaningful = [token for token in candidate_tokens if token not in grammar]
        return bool(meaningful) and any(
            token in input_tokens or token in base_tokens for token in meaningful
        )

    def polish(self, words, language, rules_sentence):
        deadline = time.monotonic() + self.timeout
        try:
            models_url = llm_endpoint(self.url, "/v1/models")
            model_data, reason = self._request_json(
                models_url,
                timeout=self.timeout,
                deadline=deadline,
            )
            if reason or not isinstance(model_data, dict):
                return None, reason or "invalid_response"
            models = model_data.get("data")
            available_models = [
                model["id"]
                for model in models or []
                if isinstance(model, dict)
                and isinstance(model.get("id"), str)
                and model["id"]
            ]
            model_name = next(
                (
                    configured
                    for configured in (self.model_name,)
                    if configured and configured in available_models
                ),
                None,
            )
            if not model_name and not self.model_name:
                model_name = available_models[0] if available_models else None
            if not model_name:
                return None, "model_unavailable"
            user_words = translate_words(words, language)
            body = json.dumps(
                {
                    "model": model_name,
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {
                            "role": "user",
                            "content": (
                                f"Language: {LANGUAGE_NAMES[language]}\n"
                                f"Signed words: {', '.join(user_words)}"
                            ),
                        },
                    ],
                    "temperature": self.temperature,
                    "max_tokens": self.max_tokens,
                    "stream": False,
                }
            ).encode("utf-8")
            completion_url = llm_endpoint(self.url, "/v1/chat/completions")
            result, reason = self._request_json(
                completion_url,
                data=body,
                timeout=self.timeout,
                deadline=deadline,
            )
        except (OSError, ValueError, HTTPError, URLError) as exc:
            return None, self._failure_reason(exc)
        if reason or not isinstance(result, dict):
            return None, reason or "invalid_response"
        try:
            message = result["choices"][0]["message"]
            content = message.get("content")
            if isinstance(content, list):
                content = "".join(
                    part.get("text", "") for part in content if isinstance(part, dict)
                )
            elif not isinstance(content, str):
                content = None
            reply = content
        except (KeyError, IndexError, AttributeError, TypeError):
            return None, "empty_reply"
        if not isinstance(reply, str):
            return None, "empty_reply"
        reply = self.clean_reply(reply)
        if not reply:
            return None, "empty_reply"
        if not self.validate_reply(reply, words, language, rules_sentence):
            return None, "unsafe_reply"
        candidate = reply.strip()
        if candidate == rules_sentence:
            return None, "unchanged"
        return candidate, None
