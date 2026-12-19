import tempfile
from pathlib import Path

from backend.auth.session_store import SessionStore
from backend.bridge.auth_api import AuthApi
from backend.bridge.profile_api import ProfileApi
from backend.db.database import Database
from backend.db.repositories.users_repo import get_user


def test_register_login_guest_logout_delete_confirmation():
    with tempfile.TemporaryDirectory() as directory:
        db = Database(Path(directory) / "test.db")
        sessions = SessionStore()
        api = AuthApi(db, sessions)
        registered = api.register_user("Test User", "Test@example.com", "password-123")
        assert registered["ok"]
        logged_out = api.logout()
        assert logged_out["ok"]
        logged_in = api.login_user("test@example.com", "password-123")
        assert logged_in["ok"]
        assert not api.login_user("test@example.com", "wrong-password")["ok"]
        guest = api.continue_as_guest()
        assert guest["ok"] and guest["data"]["isGuest"]
        guest_id = guest["data"]["userId"]
        guest_user = get_user(db, guest_id)
        assert guest_user["display_name"] == "Guest"
        assert guest_user["is_guest"] == 1
        assert guest_user["email"] is None
        assert guest_user["password_hash"] is None
        assert sessions.get()["user_id"] == guest_id
        assert sessions.get()["is_guest"] is True
        profile_api = ProfileApi(db, sessions)
        profile = profile_api.save_profile(
            {"communicationNeeds": ["hearing"], "onboardingStep": "complete"}
        )
        assert profile["ok"] and profile["data"]["isGuest"]
        assert profile["data"]["email"] is None
        assert profile["data"]["onboardingStep"] == "complete"
        assert profile_api.save_settings({"outLang": "hi", "auto_speak": False})["ok"]
        assert api.logout()["ok"]
        assert sessions.get() is None

        guest_again = api.continue_as_guest()
        assert guest_again["ok"]
        assert guest_again["data"]["userId"] == guest_id
        with db.connect() as connection:
            guest_count = connection.execute(
                "SELECT COUNT(*) FROM users WHERE is_guest = 1"
            ).fetchone()[0]
        assert guest_count == 1
        assert not api.delete_my_data(False)["ok"]
        assert api.delete_my_data(True)["ok"]
        assert sessions.get() is None
