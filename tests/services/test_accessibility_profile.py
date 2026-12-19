import pytest

from backend.services.accessibility_profile import accessibility_flags


@pytest.mark.parametrize(
    ("needs", "expected"),
    [
        (
            ["hearing"],
            {
                "large_captions": True,
                "visual_alerts": True,
                "prominent_speak": False,
                "auto_speak_offered": False,
            },
        ),
        (
            ["speech"],
            {
                "large_captions": False,
                "visual_alerts": False,
                "prominent_speak": True,
                "auto_speak_offered": True,
            },
        ),
        (
            ["hearing", "speech"],
            {
                "large_captions": True,
                "visual_alerts": True,
                "prominent_speak": True,
                "auto_speak_offered": True,
            },
        ),
        (
            [],
            {
                "large_captions": False,
                "visual_alerts": False,
                "prominent_speak": False,
                "auto_speak_offered": False,
            },
        ),
    ],
)
def test_profiles_map_to_accessibility_flags(needs, expected):
    assert accessibility_flags(needs) == expected
