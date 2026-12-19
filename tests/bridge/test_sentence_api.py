from concurrent.futures import Future

from backend.auth.session_store import SessionStore
from backend.bridge.sentence_api import SentenceApi
from backend.db.database import Database
from backend.db.repositories.settings_repo import save_settings
from backend.db.repositories.users_repo import create_guest


class FailingClient:
    def __init__(self, url):
        self.url = url

    def polish(self, words, language, rules_sentence):
        return None, "timeout"

    def health_check(self, timeout=1.0):
        return {"reachable": False, "reason": "connection_error"}

    def sentence_from_spelling(self, word, language):
        return None, "timeout"


class WorkingClient(FailingClient):
    def sentence_from_spelling(self, word, language):
        return f"I need {word.lower()}.", None


class QueuedTTS:
    def submit(self, text, language, rate):
        future = Future()
        future.set_result({"ok": True, "data": {"spoken": True}})
        return None, future


def setup_api(tmp_path):
    db = Database(tmp_path / "bridge.db")
    user_id = create_guest(db)
    sessions = SessionStore()
    sessions.create(user_id, True, "user")
    return (
        db,
        user_id,
        sessions,
        SentenceApi(
            db,
            sessions,
            llm_client_factory=FailingClient,
            tts_service=QueuedTTS(),
        ),
    )


def test_sentence_requires_session_and_rejects_bad_inputs(tmp_path):
    db = Database(tmp_path / "bridge.db")
    sessions = SessionStore()
    api = SentenceApi(db, sessions)
    assert api.build_sentence(["Help"])["error"]["code"] == "NO_SESSION"

    user_id = create_guest(db)
    sessions.create(user_id, True, "user")
    assert api.build_sentence(["../labels.json"])["error"]["code"] == "VALIDATION"
    assert api.build_sentence(["Help"] * 31)["error"]["code"] == "VALIDATION"
    assert (
        api.build_sentence(["Help"], {"language": "fr"})["error"]["code"]
        == "VALIDATION"
    )
    assert (
        api.build_sentence(["Help"], {"language": "en", "url": "http://localhost"})[
            "error"
        ]["code"]
        == "VALIDATION"
    )


def test_rules_fallback_works_when_llm_fails(tmp_path):
    db, user_id, _sessions, api = setup_api(tmp_path)
    save_settings(db, user_id, {"llm_enabled": True})
    result = api.build_sentence(["Help"], {"language": "en"})
    assert result == {
        "ok": True,
        "data": {
            "text": "I need help.",
            "source": "rules",
            "fallback_reason": "timeout",
        },
    }
    status = api.get_llm_status()
    assert status == {
        "ok": True,
        "data": {"enabled": True, "reachable": False},
    }


def test_spelled_sentence_requires_local_llm_and_valid_word(tmp_path):
    db, user_id, sessions, api = setup_api(tmp_path)
    assert api.generate_sentence_from_spelling("water", "en")["error"]["code"] == "MODEL_UNAVAILABLE"
    save_settings(db, user_id, {"llm_enabled": True})
    assert api.generate_sentence_from_spelling("water!", "en")["error"]["code"] == "VALIDATION"
    assert api.generate_sentence_from_spelling("water", "fr")["error"]["code"] == "VALIDATION"
    assert api.generate_sentence_from_spelling("water", "en")["error"]["code"] == "LLM_UNAVAILABLE"
    sessions.clear()
    assert api.generate_sentence_from_spelling("water", "en")["error"]["code"] == "NO_SESSION"


def test_spelled_sentence_returns_local_model_output(tmp_path):
    db = Database(tmp_path / "spelled.db")
    user_id = create_guest(db)
    sessions = SessionStore()
    sessions.create(user_id, True, "user")
    save_settings(db, user_id, {"llm_enabled": True})
    api = SentenceApi(db, sessions, llm_client_factory=WorkingClient)
    assert api.generate_sentence_from_spelling("water", "en") == {
        "ok": True,
        "data": {"text": "I need water.", "word": "WATER", "source": "lm_studio"},
    }


def test_phrase_validation_limit_and_per_user_isolation(tmp_path):
    db, user_id, sessions, api = setup_api(tmp_path)
    assert api.get_phrases()["data"]["language"] == "en"
    assert api.get_phrases("en")["data"]["defaults"][0]["text"] == "I need help"
    assert api.add_phrase("  I need water  ", "en")["data"]["text"] == "I need water"
    assert api.add_phrase("hello\nworld", "en")["error"]["code"] == "VALIDATION"
    assert api.add_phrase("x" * 101, "en")["error"]["code"] == "VALIDATION"
    assert api.add_phrase("Hello", "../en")["error"]["code"] == "VALIDATION"

    for index in range(19):
        assert api.add_phrase(f"Custom phrase {index}", "en")["ok"]
    assert api.add_phrase("Limit exceeded", "en")["error"]["code"] == "PHRASE_LIMIT"

    second_user = create_guest(db)
    sessions.create(second_user, True, "user")
    assert api.get_phrases("en")["data"]["custom"] == []
    sessions.create(user_id, True, "user")
    custom = api.get_phrases("en")["data"]["custom"]
    assert len(custom) == 20
    phrase_id = custom[0]["id"]
    assert api.delete_phrase(phrase_id)["data"]["deleted"]
    assert not api.delete_phrase("1")["ok"]
    sessions.clear()
    assert api.get_phrases()["error"]["code"] == "NO_SESSION"
    assert api.add_phrase("Hello", "en")["error"]["code"] == "NO_SESSION"
    assert api.delete_phrase(phrase_id)["error"]["code"] == "NO_SESSION"
    assert api.get_llm_status()["error"]["code"] == "NO_SESSION"


def test_speech_bridge_validation_and_session_requirement(tmp_path):
    _db, _user_id, sessions, api = setup_api(tmp_path)
    error, future = api.speak("x" * 501, "en", 1.0)
    assert error["error"]["code"] == "VALIDATION"
    assert future is None
    error, future = api.speak("Hello", "en", 1.0)
    assert error["ok"]
    assert future.result()["ok"]
    sessions.clear()
    error, future = api.speak("Hello", "en", 1.0)
    assert error["error"]["code"] == "NO_SESSION"
    assert future is None
