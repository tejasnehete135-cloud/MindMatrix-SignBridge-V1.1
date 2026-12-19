import math

import numpy as np
import pytest

from core.constants import FEATURE_LEN, NUM_LANDMARKS
from core.features import normalize_landmarks


def simple_hand(offset=(0.0, 0.0, 0.0), scale=1.0, mirror_x=False):
    raw = np.zeros((21, 3), dtype=np.float32)
    raw[9] = (1.0 * scale, 0.0, 0.0)
    raw[1] = (0.2 * scale, 0.1 * scale, 0.0)
    raw = raw + np.asarray(offset, dtype=np.float32)
    if mirror_x:
        raw[:, 0] *= -1
    return raw.reshape(-1)


def test_known_vector_out():
    raw = np.zeros(63, dtype=np.float32)
    raw[27:30] = (1.0, 0.0, 0.0)
    raw[3:6] = (0.2, 0.1, 0.0)
    out = normalize_landmarks(raw, "Right")
    expected = np.zeros(63, dtype=np.float32)
    expected[3:6] = (0.2, 0.1, 0.0)
    expected[27:30] = (1.0, 0.0, 0.0)
    np.testing.assert_array_equal(out, expected)


def test_translation_invariance():
    raw = simple_hand()
    shifted = (raw.reshape(21, 3) + np.array([10.0, -4.0, 7.0])).reshape(-1)
    np.testing.assert_allclose(
        normalize_landmarks(raw, "Right"),
        normalize_landmarks(shifted, "Right"),
        rtol=1e-6,
        atol=1e-7,
    )


def test_scale_invariance():
    np.testing.assert_allclose(
        normalize_landmarks(simple_hand(scale=1.0), "Right"),
        normalize_landmarks(simple_hand(scale=8.0), "Right"),
    )


def test_left_equals_mirrored_right():
    left = simple_hand(mirror_x=False).reshape(21, 3)
    left[:, 0] *= -1
    right = simple_hand(mirror_x=False)
    np.testing.assert_allclose(
        normalize_landmarks(left.reshape(-1), "Left"),
        normalize_landmarks(right, "Right"),
    )


@pytest.mark.parametrize(
    "raw",
    [
        [0.0] * 62,
        [0.0] * 64,
    ],
)
def test_wrong_length(raw):
    with pytest.raises(ValueError, match="exactly 63"):
        normalize_landmarks(raw, "Right")


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
def test_nonfinite(bad):
    raw = [0.0] * 63
    raw[0] = bad
    with pytest.raises(ValueError, match="finite"):
        normalize_landmarks(raw, "Right")


def test_zero_scale():
    with pytest.raises(ValueError, match="zero|invalid"):
        normalize_landmarks([0.0] * 63, "Right")


def test_output_dtype_and_length():
    out = normalize_landmarks(simple_hand(), "Right")
    assert out.dtype == np.float32
    assert out.shape == (FEATURE_LEN,)
    assert FEATURE_LEN == NUM_LANDMARKS * 3
