import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from backend.auth.session_store import SessionStore

SESSION_COOKIE = "mindmatrix_session"
CSRF_COOKIE = "mindmatrix_csrf"
CSRF_HEADER = "X-CSRF-Token"


@dataclass(frozen=True)
class SessionIdentity:
    token: str
    user_id: int
    is_guest: bool
    role: str


class WebSessionManager:
    def __init__(self, db, config):
        self.db = db
        self.config = config

    @property
    def cookie_name(self):
        return SESSION_COOKIE

    @staticmethod
    def _digest(token):
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    def resolve(self, token):
        if not isinstance(token, str) or not 20 <= len(token) <= 256:
            return None
        token_hash = self._digest(token)
        with self.db.connect() as connection:
            row = connection.execute(
                "SELECT s.user_id, s.is_guest, s.expires_at, u.role "
                "FROM web_sessions s JOIN users u ON u.id=s.user_id "
                "WHERE s.token_hash=?",
                (token_hash,),
            ).fetchone()
            if not row:
                return None
            try:
                expiry = datetime.fromisoformat(row["expires_at"])
                if expiry.tzinfo is None:
                    expiry = expiry.replace(tzinfo=UTC)
            except (TypeError, ValueError):
                expiry = datetime.min.replace(tzinfo=UTC)
            if expiry <= datetime.now(UTC):
                connection.execute(
                    "DELETE FROM web_sessions WHERE token_hash=?",
                    (token_hash,),
                )
                return None
            return SessionIdentity(
                token=token,
                user_id=row["user_id"],
                is_guest=bool(row["is_guest"]),
                role=row["role"],
            )

    def issue(self, response, user_id, is_guest, role, previous_token=None):
        if previous_token:
            self.revoke(previous_token)
        token = secrets.token_urlsafe(32)
        expires_at = datetime.now(UTC) + timedelta(seconds=self.config.session_ttl)
        with self.db.connect() as connection:
            connection.execute(
                "INSERT INTO web_sessions "
                "(token_hash, user_id, is_guest, expires_at) VALUES (?, ?, ?, ?)",
                (
                    self._digest(token),
                    user_id,
                    int(bool(is_guest)),
                    expires_at.isoformat(),
                ),
            )
        response.set_cookie(
            SESSION_COOKIE,
            token,
            max_age=self.config.session_ttl,
            httponly=True,
            secure=self.config.cookie_secure,
            samesite="lax",
            path="/",
        )
        csrf = secrets.token_urlsafe(32)
        self.set_csrf_cookie(response, csrf)
        return token

    def revoke(self, token):
        if not isinstance(token, str) or not token:
            return
        with self.db.connect() as connection:
            connection.execute(
                "DELETE FROM web_sessions WHERE token_hash=?",
                (self._digest(token),),
            )

    def clear_cookies(self, response):
        response.delete_cookie(
            SESSION_COOKIE,
            path="/",
            secure=self.config.cookie_secure,
            httponly=True,
            samesite="lax",
        )
        response.delete_cookie(
            CSRF_COOKIE,
            path="/",
            secure=self.config.cookie_secure,
            httponly=False,
            samesite="lax",
        )

    def set_csrf_cookie(self, response, token):
        response.set_cookie(
            CSRF_COOKIE,
            token,
            max_age=self.config.session_ttl,
            httponly=False,
            secure=self.config.cookie_secure,
            samesite="lax",
            path="/",
        )


def request_session(identity):
    store = SessionStore()
    if identity:
        store.create(identity.user_id, identity.is_guest, identity.role)
    return store
