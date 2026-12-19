import time
from collections import Counter, deque

from backend.config import (
    RECOGNITION_CONFIDENCE_THRESHOLD,
    RECOGNITION_COOLDOWN_SECONDS,
    RECOGNITION_HOLD_SECONDS,
    RECOGNITION_NO_HAND_RESET_SECONDS,
    RECOGNITION_SMOOTHING_WINDOW,
)


class PredictionSmoother:
    def __init__(
        self,
        *,
        confidence_threshold=RECOGNITION_CONFIDENCE_THRESHOLD,
        window_size=RECOGNITION_SMOOTHING_WINDOW,
        hold_seconds=RECOGNITION_HOLD_SECONDS,
        no_hand_reset_seconds=RECOGNITION_NO_HAND_RESET_SECONDS,
        cooldown_seconds=RECOGNITION_COOLDOWN_SECONDS,
        clock=None,
    ):
        if not 0 <= confidence_threshold <= 1:
            raise ValueError("confidence_threshold must be in [0, 1].")
        if window_size < 1:
            raise ValueError("window_size must be positive.")
        if min(hold_seconds, no_hand_reset_seconds, cooldown_seconds) < 0:
            raise ValueError("Smoothing durations cannot be negative.")
        self.confidence_threshold = confidence_threshold
        self.window_size = window_size
        self.hold_seconds = hold_seconds
        self.no_hand_reset_seconds = no_hand_reset_seconds
        self.cooldown_seconds = cooldown_seconds
        self.clock = clock
        self.reset()

    def reset(self):
        self.window = deque(maxlen=self.window_size)
        self.candidate = None
        self.candidate_since = None
        self.last_committed = None
        self.last_commit_at = None
        self.no_hand_since = None

    def update(self, label=None, confidence=None, *, hand_detected=True, now=None):
        now = (
            now
            if now is not None
            else (self.clock() if self.clock else time.monotonic())
        )
        if not hand_detected:
            if self.no_hand_since is None:
                self.no_hand_since = now
            if now - self.no_hand_since >= self.no_hand_reset_seconds:
                self.reset()
            return self._state("idle", None, None, 0.0, False)

        self.no_hand_since = None
        if (
            not isinstance(label, str)
            or not isinstance(confidence, (int, float))
            or not 0 <= confidence <= 1
        ):
            raise ValueError("A prediction requires a label and confidence in [0, 1].")

        if confidence < self.confidence_threshold:
            return self._state("detecting", label, float(confidence), 0.0, False)

        self.window.append((label, float(confidence)))
        counts = Counter(item[0] for item in self.window)
        majority_label, majority_count = counts.most_common(1)[0]
        has_majority = majority_count > len(self.window) / 2
        if not has_majority:
            self.candidate = None
            self.candidate_since = None
            return self._state("detecting", label, float(confidence), 0.0, False)

        matching = [score for name, score in self.window if name == majority_label]
        mean_confidence = sum(matching) / len(matching)
        if majority_label != self.candidate:
            self.candidate = majority_label
            self.candidate_since = now

        hold_progress = min(
            1.0,
            max(0.0, (now - self.candidate_since) / self.hold_seconds)
            if self.hold_seconds
            else 1.0,
        )
        cooldown_elapsed = (
            self.last_commit_at is None
            or now - self.last_commit_at >= self.cooldown_seconds
        )
        if hold_progress >= 1.0 and (
            self.last_committed != majority_label or cooldown_elapsed
        ):
            self.last_committed = majority_label
            self.last_commit_at = now
            return self._state(
                "committed",
                majority_label,
                mean_confidence,
                1.0,
                True,
            )
        return self._state(
            "holding",
            majority_label,
            mean_confidence,
            hold_progress,
            False,
        )

    @staticmethod
    def _state(state, label, confidence, hold_progress, committed):
        return {
            "state": state,
            "label": label,
            "confidence": confidence,
            "hold_progress": hold_progress,
            "committed": committed,
        }
