import math
import threading
import time

from backend.config import RECOGNITION_CONFIDENCE_THRESHOLD
from backend.db.repositories.settings_repo import get_settings
from backend.services.predictor import OnnxPredictor, PredictionUnavailable
from backend.services.smoothing import PredictionSmoother
from core.constants import FEATURE_LEN
from core.features import normalize_landmarks, validate_landmarks


class RecognitionApi:
    def __init__(
        self,
        sessions,
        db=None,
        max_per_second=25,
        clock=None,
        predictor=None,
        smoother_factory=PredictionSmoother,
    ):
        self.sessions = sessions
        self.db = db
        self.max_per_second = max_per_second
        self.clock = clock or time.monotonic
        self.predictor = predictor or OnnxPredictor()
        self.smoother_factory = smoother_factory
        self.timestamps = []
        self.rate_lock = threading.Lock()
        self.recognition_lock = threading.RLock()
        self.smoother = None
        self.smoother_session = None
        self.thresholds = {}

    @staticmethod
    def _session_key(session):
        return (session.get("user_id"), session.get("started_at"))

    @staticmethod
    def _valid_landmark(value):
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            return False
        try:
            return math.isfinite(value) and -5 <= value <= 5
        except OverflowError:
            return False

    def _threshold_for(self, session):
        key = self._session_key(session)
        if key in self.thresholds:
            return self.thresholds[key]
        threshold = RECOGNITION_CONFIDENCE_THRESHOLD
        if self.db is not None:
            settings = get_settings(self.db, session["user_id"])
            sensitivity = settings.get("sensitivity")
            if isinstance(sensitivity, (int, float)) and not isinstance(
                sensitivity, bool
            ):
                threshold = min(1.0, max(0.0, float(sensitivity) / 100))
        self.thresholds[key] = threshold
        return threshold

    def _get_smoother(self, session):
        key = self._session_key(session)
        if self.smoother is None or self.smoother_session != key:
            self.smoother = self.smoother_factory(
                confidence_threshold=self._threshold_for(session),
                clock=self.clock,
            )
            self.smoother_session = key
        return self.smoother

    def update_sensitivity(self, session, sensitivity):
        if not session or not isinstance(sensitivity, (int, float)):
            return
        key = self._session_key(session)
        threshold = min(1.0, max(0.0, float(sensitivity) / 100))
        with self.recognition_lock:
            self.thresholds[key] = threshold
            if self.smoother is not None and self.smoother_session == key:
                self.smoother.confidence_threshold = threshold

    def classify_landmarks(self, landmarks, handedness):
        session = self.sessions.get()
        if not session:
            return {
                "ok": False,
                "error": {"code": "NO_SESSION", "message": "No active session."},
            }
        if (
            not isinstance(landmarks, list)
            or len(landmarks) != FEATURE_LEN
            or not all(self._valid_landmark(value) for value in landmarks)
        ):
            return {
                "ok": False,
                "error": {
                    "code": "VALIDATION",
                    "message": (
                        f"Landmarks must be {FEATURE_LEN} finite floats from -5 to 5."
                    ),
                },
            }
        if handedness not in ("Left", "Right"):
            return {
                "ok": False,
                "error": {
                    "code": "VALIDATION",
                    "message": "Handedness must be Left or Right.",
                },
            }

        now = self.clock()
        with self.rate_lock:
            self.timestamps = [stamp for stamp in self.timestamps if now - stamp < 1.0]
            if len(self.timestamps) >= self.max_per_second:
                return {
                    "ok": False,
                    "error": {
                        "code": "RATE_LIMITED",
                        "message": (
                            f"Landmark requests exceed {self.max_per_second} per second."
                        ),
                    },
                }
            self.timestamps.append(now)

        try:
            validate_landmarks(landmarks, handedness)
            normalize_landmarks(landmarks, handedness)
        except (ValueError, TypeError) as exc:
            return {
                "ok": False,
                "error": {"code": "VALIDATION", "message": str(exc)},
            }

        status = self.predictor.status()
        if not status["loaded"]:
            reason = status.get("reason")
            if reason in (None, "", "model_not_loaded"):
                reason = "model_not_found"
            return {
                "ok": True,
                "data": {
                    "ready": False,
                    "reason": reason,
                },
            }

        try:
            with self.recognition_lock:
                prediction = self.predictor.predict(landmarks, handedness)
                state = self._get_smoother(session).update(
                    prediction["label"],
                    prediction["confidence"],
                    now=now,
                )
        except (PredictionUnavailable, ValueError, TypeError) as exc:
            return {
                "ok": False,
                "error": {
                    "code": "PREDICTION_ERROR",
                    "message": str(exc),
                },
            }
        return {
            "ok": True,
            "data": {
                "ready": True,
                **state,
                "alternatives": prediction["alternatives"],
            },
        }

    def get_model_status(self):
        status = self.predictor.status()
        if not status["loaded"] and status.get("reason") in (
            None,
            "",
            "model_not_loaded",
        ):
            status = {**status, "reason": "model_not_found"}
        return {"ok": True, "data": status}

    def reset_recognition(self):
        session = self.sessions.get()
        if not session:
            return {
                "ok": False,
                "error": {"code": "NO_SESSION", "message": "No active session."},
            }
        with self.recognition_lock:
            if self.smoother is not None:
                self.smoother.reset()
            return {"ok": True, "data": {"reset": True}}

    def clear_session(self, session=None):
        with self.recognition_lock:
            if self.smoother is not None:
                self.smoother.reset()
            if session:
                self.thresholds.pop(self._session_key(session), None)
            self.smoother = None
            self.smoother_session = None
