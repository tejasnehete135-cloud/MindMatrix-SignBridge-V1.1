import json

from backend.bridge.schemas import validate_profile
from backend.bridge.validators import validate_setting
from backend.db.repositories.settings_repo import get_settings, save_settings
from backend.db.repositories.users_repo import get_user, save_profile
from backend.services.accessibility_profile import accessibility_flags


class ProfileApi:
    def __init__(self, db, sessions):
        self.db = db
        self.sessions = sessions

    def _current_user(self):
        session = self.sessions.get()
        if not session:
            return None
        return get_user(self.db, session["user_id"])

    def get_profile(self):
        user = self._current_user()
        if not user:
            return {
                "ok": False,
                "error": {"code": "NO_SESSION", "message": "No active session."},
            }
        try:
            languages = json.loads(user["languages"])
            if not isinstance(languages, list):
                languages = ["en"]
        except (json.JSONDecodeError, TypeError):
            languages = ["en"]
        profile = {
            "name": user["display_name"],
            "email": None if user["is_guest"] else user["email"],
            "isGuest": bool(user["is_guest"]),
            "role": user["role"],
            "communicationNeeds": [
                *(["hearing"] if user["needs_hearing"] else []),
                *(["speech"] if user["needs_speech"] else []),
            ],
            "communicationNotes": user["needs_notes"] or "",
            "accessibilityFlags": accessibility_flags(
                [
                    *(["hearing"] if user["needs_hearing"] else []),
                    *(["speech"] if user["needs_speech"] else []),
                ]
            ),
            "preferredLanguages": languages,
            "defaultLanguage": languages[0] if languages else "en",
            "onboardingStep": user["onboarding_step"],
        }
        return {"ok": True, "data": profile}

    def save_profile(self, fields):
        if not validate_profile(fields):
            return {
                "ok": False,
                "error": {"code": "VALIDATION", "message": "Invalid profile fields."},
            }
        user = self._current_user()
        if not user:
            return {
                "ok": False,
                "error": {"code": "NO_SESSION", "message": "No active session."},
            }
        save_profile(self.db, user["id"], fields)
        return {"ok": True, "data": self.get_profile()["data"]}

    def get_settings(self):
        user = self._current_user()
        if not user:
            return {
                "ok": False,
                "error": {"code": "NO_SESSION", "message": "No active session."},
            }
        return {"ok": True, "data": get_settings(self.db, user["id"])}

    def save_settings(self, values):
        if not isinstance(values, dict) or not values:
            return {
                "ok": False,
                "error": {"code": "VALIDATION", "message": "Invalid settings."},
            }
        if any(not validate_setting(key, value) for key, value in values.items()):
            return {
                "ok": False,
                "error": {"code": "VALIDATION", "message": "Invalid settings."},
            }
        user = self._current_user()
        if not user:
            return {
                "ok": False,
                "error": {"code": "NO_SESSION", "message": "No active session."},
            }
        save_settings(self.db, user["id"], values)
        return {"ok": True, "data": get_settings(self.db, user["id"])}
