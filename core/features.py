"""Single source of truth for MediaPipe hand landmark normalization."""

import math
from collections.abc import Sequence
from numbers import Real

import numpy as np

from core.constants import FEATURE_LEN, NUM_LANDMARKS


def validate_landmarks(raw: Sequence[float], handedness: str) -> None:
    if isinstance(raw, (str, bytes)) or not hasattr(raw, "__len__"):
        raise ValueError(
            f"Landmarks must be a sequence of exactly {FEATURE_LEN} finite floats."
        )
    if len(raw) != FEATURE_LEN:
        raise ValueError(
            f"Landmarks must contain exactly {FEATURE_LEN} values "
            f"({NUM_LANDMARKS} landmarks × 3 coordinates)."
        )
    if any(isinstance(value, bool) or not isinstance(value, Real) for value in raw):
        raise ValueError("Landmarks must contain only finite numeric values.")
    try:
        values = np.asarray(raw, dtype=np.float32)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Landmarks must contain only finite numeric values.") from exc
    if not np.all(np.isfinite(values)):
        raise ValueError("Landmarks must contain only finite values.")
    if handedness not in ("Left", "Right"):
        raise ValueError("Handedness must be 'Left' or 'Right'.")


def normalize_landmarks(raw: Sequence[float], handedness: str) -> np.ndarray:
    """Translate, scale, and optionally mirror 21 3D landmarks.

    Formula: for each landmark p_i, q_i = (p_i - p_0) / ||p_9 - p_0||.
    The wrist (index 0) becomes the origin and the wrist-to-middle-finger-MCP
    distance (index 9) becomes 1. Left-hand input is mirrored on x after
    translation to match right-hand orientation (x -> -x). The convention is
    left-hand input is normalized as if viewed as a mirrored right hand.
    """
    validate_landmarks(raw, handedness)
    values = np.asarray(raw, dtype=np.float32)
    points = values.reshape(NUM_LANDMARKS, 3)
    translated = points - points[0]
    scale = float(np.linalg.norm(translated[9]))
    if not math.isfinite(scale) or scale <= 1e-12:
        raise ValueError("Zero or invalid wrist-to-middle-finger scale.")

    translated /= scale
    if handedness == "Left":
        translated[:, 0] *= -1.0
    return np.ascontiguousarray(translated.reshape(FEATURE_LEN), dtype=np.float32)
