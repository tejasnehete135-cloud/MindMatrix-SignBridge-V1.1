from backend.bridge.schemas import validate_profile
from backend.bridge.validators import validate_external_url, validate_setting


def test_external_url_validation():
    for url in (
        "http://example.com",
        "https://example.com/path?q=value",
        "http://[::1]:8080/",
    ):
        assert validate_external_url(url)

    for url in (
        "",
        " file:///tmp/file",
        "file:///tmp/file",
        "javascript:alert(1)",
        "http://user:pass@example.com",
        "http://example.com:0",
        "http://example.com:invalid",
        "https://example.com\\@evil.test",
        "https://example.com\n",
    ):
        assert not validate_external_url(url)


def test_profile_and_settings_validation():
    assert validate_profile({"communicationNeeds": ["hearing"]})
    assert validate_profile({"preferredLanguages": ["en", "mr"]})
    assert not validate_profile({"preferredLanguages": ["fr"]})
    assert not validate_profile({"user_id": 1})
    assert not validate_profile({"communicationNotes": "x" * 501})
    assert not validate_profile({"onboardingStep": "unknown"})
    assert validate_setting("sensitivity", 80)
    assert validate_setting("calibrationDismissed", True)
    assert validate_setting("llm_enabled", False)
    assert validate_setting("auto_speak", False)
    assert validate_setting("quick_phrase_append", True)
    assert validate_setting("llm_url", "http://127.0.0.1:1234")
    assert validate_setting("llm_url", "")
    assert not validate_setting("llm_url", "https://example.com")
    assert not validate_setting("calibrationDismissed", "yes")
    assert not validate_setting("unknown", True)
    assert not validate_setting("motion", "true")
    assert not validate_setting("camera", "'; DROP TABLE users;--")


def test_classify_landmarks_validation():
    from backend.auth.session_store import SessionStore
    from backend.bridge.recognition_api import RecognitionApi

    sessions = SessionStore()
    sessions.create(1, False, "user")
    api = RecognitionApi(sessions)
    valid = [0.0] * 63
    valid[27:30] = [1.0, 0.0, 0.0]
    assert api.classify_landmarks(valid, "Right")["data"]["reason"] == "model_not_found"
    assert not api.classify_landmarks([0.0] * 62, "Right")["ok"]
    assert not api.classify_landmarks([0.0] * 64, "Right")["ok"]
    assert not api.classify_landmarks(["0"] * 63, "Right")["ok"]
    assert not api.classify_landmarks([float("nan")] + [0.0] * 62, "Right")["ok"]
    assert not api.classify_landmarks([100.0] * 63, "Right")["ok"]
    assert not api.classify_landmarks([0.0] * 63, "Middle")["ok"]


