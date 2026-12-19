import math

import pytest

from backend.auth.session_store import SessionStore
from backend.bridge.recognition_api import RecognitionApi
from core.constants import FEATURE_LEN


class Clock:
    def __init__(self):
        self.value = 0.0

    def __call__(self):
        return self.value


class ReadyPredictor:
    def status(self):
        return {
            "version": "test",
            "vocabularyCount": 4,
            "loaded": True,
            "demo": False,
            "reason": None,
        }

    def predict(self, landmarks, handedness):
        return {
            "label": "Hello",
            "confidence": 0.95,
            "alternatives": [{"label": "No", "confidence": 0.05}],
        }


class MissingPredictor:
    def status(self):
        return {
            "version": None,
            "vocabularyCount": 10,
            "loaded": False,
            "demo": False,
            "reason": "model_not_found",
        }

    def reload(self):
        return self.status()


def valid_landmarks():
    values = [0.0] * FEATURE_LEN
    values[27] = 1.0
    return values


def test_recognition_requires_session_and_returns_model_not_ready():
    sessions = SessionStore()
    api = RecognitionApi(sessions, predictor=MissingPredictor())
    assert (
        api.classify_landmarks(valid_landmarks(), "Right")["error"]["code"]
        == "NO_SESSION"
    )
    sessions.create(1, True, "user")
    response = api.classify_landmarks(valid_landmarks(), "Right")
    assert response == {
        "ok": True,
        "data": {"ready": False, "reason": "model_not_found"},
    }


def test_ready_prediction_has_smoothed_state_and_no_paths():
    sessions = SessionStore()
    sessions.create(1, True, "user")
    api = RecognitionApi(
        sessions,
        predictor=ReadyPredictor(),
        clock=Clock(),
    )
    response = api.classify_landmarks(valid_landmarks(), "Right")
    assert response["ok"]
    assert response["data"]["ready"]
    assert response["data"]["state"] == "holding"
    assert response["data"]["label"] == "Hello"
    assert response["data"]["confidence"] == 0.95
    assert response["data"]["alternatives"] == [{"label": "No", "confidence": 0.05}]

    status = api.get_model_status()
    assert status["ok"]
    assert status["data"]["version"] == "test"
    assert status["data"]["loaded"] is True
    assert not any("path" in key.lower() for key in status["data"])


def test_recognition_rate_limit_and_reset():
    sessions = SessionStore()
    sessions.create(1, True, "user")
    clock = Clock()
    api = RecognitionApi(
        sessions,
        max_per_second=1,
        clock=clock,
        predictor=ReadyPredictor(),
    )
    assert api.classify_landmarks(valid_landmarks(), "Right")["ok"]
    assert (
        api.classify_landmarks(valid_landmarks(), "Right")["error"]["code"]
        == "RATE_LIMITED"
    )
    assert api.reset_recognition()["data"]["reset"]


def test_extremely_large_landmark_integer_is_rejected():
    sessions = SessionStore()
    sessions.create(1, True, "user")
    api = RecognitionApi(sessions, predictor=MissingPredictor())
    values = valid_landmarks()
    values[0] = 10**10000
    assert api.classify_landmarks(values, "Right")["error"]["code"] == "VALIDATION"


@pytest.mark.parametrize(
    ("landmarks", "handedness"),
    [
        ([0.0] * (FEATURE_LEN - 1), "Right"),
        ([0.0] * (FEATURE_LEN + 1), "Right"),
        ([math.nan] * FEATURE_LEN, "Right"),
        ([math.inf] * FEATURE_LEN, "Right"),
        ([0.0] * FEATURE_LEN, "Both"),
        ("invalid", "Right"),
    ],
)
def test_malformed_landmark_payload_is_rejected(landmarks, handedness):
    sessions = SessionStore()
    sessions.create(1, True, "user")
    api = RecognitionApi(sessions, predictor=MissingPredictor())
    result = api.classify_landmarks(landmarks, handedness)
    assert result["ok"] is False
    assert result["error"]["code"] == "VALIDATION"
