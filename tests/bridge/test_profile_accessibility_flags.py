import tempfile
from pathlib import Path

from backend.auth.session_store import SessionStore
from backend.bridge.profile_api import ProfileApi
from backend.db.database import Database
from backend.db.repositories.users_repo import create_user


def test_profile_api_returns_flags_for_saved_disability_choices():
    with tempfile.TemporaryDirectory() as directory:
        db = Database(Path(directory) / "profile.db")
        user_id = create_user(db, "Test User", "profile@example.test", "hash")
        sessions = SessionStore()
        sessions.create(user_id, False, "user")
        api = ProfileApi(db, sessions)

        for needs, expected in (
            ([], (False, False, False, False)),
            (["hearing"], (True, True, False, False)),
            (["speech"], (False, False, True, True)),
            (["hearing", "speech"], (True, True, True, True)),
        ):
            assert api.save_profile({"communicationNeeds": needs})["ok"]
            flags = api.get_profile()["data"]["accessibilityFlags"]
            assert tuple(flags.values()) == expected
