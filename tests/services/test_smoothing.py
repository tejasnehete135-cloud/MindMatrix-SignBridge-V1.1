import pytest

from backend.services.smoothing import PredictionSmoother


class Clock:
    def __init__(self):
        self.value = 0.0

    def __call__(self):
        return self.value

    def advance(self, seconds):
        self.value += seconds


def test_below_threshold_frames_are_ignored():
    smoother = PredictionSmoother(clock=Clock())
    state = smoother.update("Hello", 0.79)
    assert state == {
        "state": "detecting",
        "label": "Hello",
        "confidence": 0.79,
        "hold_progress": 0.0,
        "committed": False,
    }
    assert not smoother.window


def test_majority_vote_selects_stable_label():
    smoother = PredictionSmoother(window_size=4, clock=Clock())
    for label in ("Hello", "No", "Hello"):
        state = smoother.update(label, 0.9)
    assert state["label"] == "Hello"
    assert state["state"] == "holding"
    assert state["hold_progress"] == 0


def test_commit_requires_hold_time():
    clock = Clock()
    smoother = PredictionSmoother(window_size=1, hold_seconds=0.6, clock=clock)
    assert not smoother.update("Hello", 0.9)["committed"]
    clock.advance(0.59)
    assert not smoother.update("Hello", 0.9)["committed"]
    clock.advance(0.01)
    state = smoother.update("Hello", 0.9)
    assert state["state"] == "committed"
    assert state["committed"]
    assert state["hold_progress"] == 1


def test_same_sign_does_not_double_commit_before_cooldown():
    clock = Clock()
    smoother = PredictionSmoother(
        window_size=1,
        hold_seconds=0,
        cooldown_seconds=0.8,
        clock=clock,
    )
    assert smoother.update("Hello", 0.9)["committed"]
    clock.advance(0.79)
    assert not smoother.update("Hello", 0.9)["committed"]
    clock.advance(0.01)
    assert smoother.update("Hello", 0.9)["committed"]


def test_no_hand_for_reset_window_period_resets_state():
    clock = Clock()
    smoother = PredictionSmoother(
        window_size=1,
        hold_seconds=0.1,
        no_hand_reset_seconds=0.5,
        clock=clock,
    )
    assert not smoother.update("Hello", 0.9)["committed"]
    clock.advance(0.1)
    assert smoother.update("Hello", 0.9)["committed"]
    clock.advance(0.2)
    smoother.update(hand_detected=False)
    clock.advance(0.5)
    state = smoother.update(hand_detected=False)
    assert state["state"] == "idle"
    assert not smoother.window
    clock.advance(0.01)
    assert not smoother.update("Hello", 0.9)["committed"]


def test_flicker_between_labels_does_not_commit():
    clock = Clock()
    smoother = PredictionSmoother(clock=clock)
    for index in range(24):
        state = smoother.update("Hello" if index % 2 == 0 else "No", 0.95)
        assert not state["committed"]
        clock.advance(0.05)


def test_manual_reset_clears_window_and_hold():
    smoother = PredictionSmoother(window_size=1, hold_seconds=1, clock=Clock())
    smoother.update("Hello", 0.9)
    smoother.reset()
    assert not smoother.window
    assert smoother.candidate is None
    assert smoother.last_committed is None


def test_invalid_confidence_is_rejected():
    smoother = PredictionSmoother(clock=Clock())
    with pytest.raises(ValueError, match="prediction"):
        smoother.update("Hello", float("nan"))
