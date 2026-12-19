import sqlite3

from argon2 import PasswordHasher

from backend.auth.passwords import hash_password, validate_password, verify_password
from backend.auth.rate_limit import LoginRateLimiter
from backend.bridge.validators import validate_email, validate_name
from backend.db.repositories.users_repo import (
    create_guest,
    create_user,
    delete_user,
    find_by_email,
    latest_guest_id,
)


class AuthApi:
    def __init__(self, db, sessions, rate_limiter=None):
        self.db = db
        self.sessions = sessions
        self.rate_limiter = rate_limiter or LoginRateLimiter()
        self.dummy_hash = PasswordHasher().hash(
            "offline-dummy-password-not-a-real-account"
        )

    def register_user(self, name, email, password):
        name = name.strip() if isinstance(name, str) else name
        email = email.strip().lower() if isinstance(email, str) else email
        if not validate_name(name):
            return {
                "ok": False,
                "error": {"code": "VALIDATION", "message": "Invalid name."},
            }
        if not validate_email(email):
            return {
                "ok": False,
                "error": {"code": "VALIDATION", "message": "Invalid email."},
            }
        if not validate_password(password):
            return {
                "ok": False,
                "error": {
                    "code": "VALIDATION",
                    "message": "Password must be 8 to 128 characters.",
                },
            }
        if find_by_email(self.db, email):
            return {
                "ok": False,
                "error": {
                    "code": "EMAIL_EXISTS",
                    "message": "An account with this email already exists.",
                },
            }
        try:
            password_hash = hash_password(password)
            user_id = create_user(self.db, name, email, password_hash)
        except (sqlite3.IntegrityError, ValueError, OSError):
            return {
                "ok": False,
                "error": {
                    "code": "REGISTRATION_FAILED",
                    "message": "Could not create account.",
                },
            }
        session = self.sessions.create(user_id, False, "user")
        return {
            "ok": True,
            "data": {"userId": user_id, "role": "user", "session": session},
        }

    def login_user(self, email, password):
        email = email.strip().lower() if isinstance(email, str) else email
        if not validate_email(email) or not isinstance(password, str):
            return {
                "ok": False,
                "error": {
                    "code": "INVALID_CREDENTIALS",
                    "message": "Incorrect email or password.",
                },
            }
        if self.rate_limiter.is_locked(email):
            return {
                "ok": False,
                "error": {
                    "code": "TOO_MANY_ATTEMPTS",
                    "message": "Too many attempts. Try again later.",
                },
            }
        user = find_by_email(self.db, email)
        password_hash = (
            user["password_hash"] if user and user["password_hash"] else self.dummy_hash
        )
        valid = verify_password(password_hash, password)
        if not user or not valid or user["is_guest"]:
            self.rate_limiter.record_failure(email)
            return {
                "ok": False,
                "error": {
                    "code": "INVALID_CREDENTIALS",
                    "message": "Incorrect email or password.",
                },
            }
        self.rate_limiter.record_success(email)
        session = self.sessions.create(user["id"], False, user["role"])
        return {
            "ok": True,
            "data": {"userId": user["id"], "role": user["role"], "session": session},
        }

    def continue_as_guest(self):
        user_id = latest_guest_id(self.db)
        if user_id is None:
            user_id = create_guest(self.db)
        session = self.sessions.create(user_id, True, "user")
        return {
            "ok": True,
            "data": {
                "userId": user_id,
                "role": "user",
                "isGuest": True,
                "session": session,
            },
        }

    def logout(self):
        self.sessions.clear()
        return {"ok": True, "data": {"loggedOut": True}}

    def delete_my_data(self, confirm, password=None):
        session = self.sessions.get()
        if not isinstance(confirm, bool) or not confirm:
            return {
                "ok": False,
                "error": {
                    "code": "CONFIRMATION_REQUIRED",
                    "message": "Confirmation is required.",
                },
            }
        if not session:
            return {
                "ok": False,
                "error": {"code": "NO_SESSION", "message": "No active session."},
            }
        user = __import__(
            "backend.db.repositories.users_repo", fromlist=["get_user"]
        ).get_user(self.db, session["user_id"])
        if not user:
            self.sessions.clear()
            return {"ok": True, "data": {"deleted": True}}
        if not user["is_guest"] and (
            not isinstance(password, str)
            or not verify_password(user["password_hash"], password)
        ):
            return {
                "ok": False,
                "error": {
                    "code": "INVALID_CREDENTIALS",
                    "message": "Incorrect password.",
                },
            }
        delete_user(self.db, user["id"])
        self.sessions.clear()
        return {"ok": True, "data": {"deleted": True}}
