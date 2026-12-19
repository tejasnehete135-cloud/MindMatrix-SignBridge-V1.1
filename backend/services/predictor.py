import threading
import time

import numpy as np

from core.constants import FEATURE_LEN
from core.features import normalize_landmarks
from core.model_io import ModelLoadError, load_onnx_model


class PredictionUnavailable(RuntimeError):
    pass


class OnnxPredictor:
    def __init__(self, model_dir=None, *, allow_unsafe=None):
        self.model_dir = model_dir
        self.allow_unsafe = allow_unsafe
        self.lock = threading.RLock()
        self.bundle = None
        self.reason = "model_not_loaded"
        self.labels = []
        self.model_card = {}
        self.last_latency_ms = None
        self.reload()

    def reload(self, model_dir=None):
        with self.lock:
            previous_bundle = self.bundle
            previous_labels = self.labels
            previous_card = self.model_card
            previous_reason = self.reason
            candidate_model_dir = model_dir if model_dir is not None else self.model_dir
            self.bundle = None
            try:
                options = {}
                if candidate_model_dir is not None:
                    from pathlib import Path

                    candidate_model_dir = Path(candidate_model_dir)
                    options = {
                        "model_path": candidate_model_dir / "static_model.onnx",
                        "labels_path": candidate_model_dir / "labels.json",
                        "model_card_path": candidate_model_dir / "model_card.json",
                    }
                if self.allow_unsafe is not None:
                    options["allow_unsafe"] = self.allow_unsafe
                self.bundle = load_onnx_model(**options)
                if candidate_model_dir is not None:
                    self.model_dir = candidate_model_dir
                self.labels = self.bundle.labels
                self.model_card = self.bundle.model_card
                self.reason = None
            except ModelLoadError as exc:
                if previous_bundle is not None:
                    self.bundle = previous_bundle
                    self.labels = previous_labels
                    self.model_card = previous_card
                    self.reason = previous_reason
                    return self.status()
                self.reason = exc.reason
                self.labels = exc.labels
                self.model_card = exc.model_card
            return self.status()

    def status(self):
        with self.lock:
            version = (
                self.model_card.get("version") or self.model_card.get("date")
                if self.bundle is not None
                else None
            )
            if (
                not isinstance(version, str)
                or len(version) > 64
                or "/" in version
                or "\\" in version
            ):
                version = None
            return {
                "version": version,
                "vocabularyCount": len(self.labels),
                "loaded": self.bundle is not None,
                "demo": bool(self.bundle and self.bundle.demo),
                "reason": self.reason,
            }

    def predict(self, raw_landmarks, handedness):
        with self.lock:
            bundle = self.bundle
        if bundle is None:
            raise PredictionUnavailable(self.reason or "model_not_loaded")
        started = time.perf_counter()
        features = normalize_landmarks(raw_landmarks, handedness)
        output = bundle.session.run(
            [bundle.output_name],
            {bundle.input_name: features.reshape(1, FEATURE_LEN)},
        )[0]
        scores = np.asarray(output, dtype=np.float64)
        if scores.shape != (1, len(bundle.labels)) or not np.all(np.isfinite(scores)):
            raise PredictionUnavailable("model_output_invalid")
        scores = scores[0]
        if bundle.output_is_logits:
            scores = np.exp(scores - np.max(scores))
            scores /= scores.sum()
        elif (
            np.any(scores < 0)
            or np.any(scores > 1)
            or not np.isclose(float(scores.sum()), 1.0, atol=1e-3)
        ):
            raise PredictionUnavailable("model_probabilities_invalid")

        order = np.argsort(-scores, kind="stable")
        best = int(order[0])
        self.last_latency_ms = (time.perf_counter() - started) * 1000
        return {
            "label": bundle.labels[best],
            "confidence": float(scores[best]),
            "alternatives": [
                {
                    "label": bundle.labels[int(index)],
                    "confidence": float(scores[int(index)]),
                }
                for index in order[1:4]
            ],
        }
