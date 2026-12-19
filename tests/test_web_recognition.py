from types import SimpleNamespace

from backend.services.llm_client import LLMClient
from backend.web.routers.recognition import classify_landmarks
from backend.web.schemas import LandmarkRequest


def valid_hand_landmarks():
    return [coordinate for index in range(21) for coordinate in (index % 5, index // 5, index * 0.01)]


class Predictor:
    def __init__(self, loaded):
        self.loaded = loaded

    def status(self):
        return {
            "loaded": self.loaded,
            "reason": None if self.loaded else "model_not_found",
        }

    def predict(self, landmarks, handedness):
        return {"label": "Hello", "confidence": 0.95, "alternatives": []}


def test_web_recognition_returns_missing_model():
    context = SimpleNamespace(platform=SimpleNamespace(predictor=Predictor(False)))
    body = LandmarkRequest(landmarks=[0.0] * 63, handedness="Right")
    result = classify_landmarks(body, context)
    assert result["data"] == {"ready": False, "reason": "model_not_found"}


def test_web_recognition_returns_prediction():
    context = SimpleNamespace(platform=SimpleNamespace(predictor=Predictor(True)))
    body = LandmarkRequest(landmarks=[0.0] * 63, handedness="Right")
    result = classify_landmarks(body, context)
    assert result["data"]["ready"]
    assert result["data"]["label"] == "Hello"


def test_llm_letter_parser_accepts_one_letter_and_rejects_ambiguous_reply(monkeypatch):
    monkeypatch.setattr(LLMClient, "_available_chat_model", lambda _self, _deadline: ("test-model", None))
    monkeypatch.setattr(
        LLMClient,
        "_request_json",
        staticmethod(lambda *args, **kwargs: ({"choices": [{"message": {"content": "S"}}]}, None)),
    )
    client = LLMClient(model_name="qwen/qwen3-4b")
    letter, reason = client.recognize_letter(valid_hand_landmarks(), "Right")
    assert letter == "S"
    assert reason is None

    monkeypatch.setattr(
        LLMClient,
        "_request_json",
        staticmethod(lambda *args, **kwargs: ({"choices": [{"message": {"content": "This looks like S"}}]}, None)),
    )
    letter, reason = client.recognize_letter(valid_hand_landmarks(), "Right")
    assert letter is None
    assert reason == "ambiguous_pose"
