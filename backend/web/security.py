import hmac
import json
import threading
import time
from collections import defaultdict, deque

from fastapi import Request
from starlette.types import Receive, Scope, Send

from backend.web.responses import ApiError
from backend.web.sessions import CSRF_COOKIE, CSRF_HEADER


class WindowRateLimiter:
    def __init__(self, clock=None):
        self.clock = clock or time.monotonic
        self.events = defaultdict(deque)
        self.lock = threading.Lock()

    def allow(self, scope, key, limit, window_seconds):
        now = self.clock()
        bucket = (scope, key)
        with self.lock:
            events = self.events[bucket]
            while events and now - events[0] >= window_seconds:
                events.popleft()
            if len(events) >= limit:
                return False
            events.append(now)
            return True


def _rate_key(config, value):
    return hmac.digest(
        config.secret_key.encode("utf-8"),
        str(value).encode("utf-8"),
        "sha256",
    ).hex()


def enforce_rate_limit(request, action, *, limit, window_seconds, identity=""):
    client_host = request.client.host if request.client else "unknown"
    config = request.app.state.config
    value = f"{client_host}:{identity}"
    if not request.app.state.auth_rate_limiter.allow(
        action,
        _rate_key(config, value),
        limit,
        window_seconds,
    ):
        raise ApiError(429, "TOO_MANY_ATTEMPTS", "Too many requests. Try again later.")


def require_csrf(request: Request):
    config = request.app.state.config
    origin = request.headers.get("origin")
    if origin and origin.rstrip("/") not in config.allowed_origins:
        raise ApiError(403, "CSRF_INVALID", "Request origin is not allowed.")
    cookie = request.cookies.get(CSRF_COOKIE, "")
    header = request.headers.get(CSRF_HEADER, "")
    if not cookie or not header or not hmac.compare_digest(cookie, header):
        raise ApiError(403, "CSRF_INVALID", "A valid CSRF token is required.")


class SecurityHeadersMiddleware:
    def __init__(self, app, config):
        self.app = app
        self.config = config
        self.csp = (
            "default-src 'self'; base-uri 'self'; object-src 'none'; "
            "frame-ancestors 'none'; form-action 'self'; "
            "script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval'; "
            "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
            "media-src 'self' blob:; connect-src 'self'; worker-src 'self' blob:; "
            "font-src 'self' data:"
        )

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                headers.extend(
                    [
                        (b"x-content-type-options", b"nosniff"),
                        (b"x-frame-options", b"DENY"),
                        (b"referrer-policy", b"strict-origin-when-cross-origin"),
                        (b"content-security-policy", self.csp.encode("ascii")),
                    ]
                )
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_with_headers)


class RequestSizeLimitMiddleware:
    def __init__(self, app, maximum_bytes):
        self.app = app
        self.maximum_bytes = maximum_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http" or not scope["path"].startswith("/api/"):
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        content_length = headers.get(b"content-length")
        if content_length:
            try:
                too_large = int(content_length) > self.maximum_bytes
            except ValueError:
                too_large = True
            if too_large:
                await self._reject(send)
                return

        consumed = 0

        async def limited_receive():
            nonlocal consumed
            message = await receive()
            if message["type"] == "http.request":
                consumed += len(message.get("body", b""))
                if consumed > self.maximum_bytes:
                    raise _BodyTooLarge
            return message

        try:
            await self.app(scope, limited_receive, send)
        except _BodyTooLarge:
            await self._reject(send)

    async def _reject(self, send):
        payload = json.dumps(
            {
                "ok": False,
                "error": {
                    "code": "REQUEST_TOO_LARGE",
                    "message": "Request body exceeds the allowed size.",
                },
            },
            separators=(",", ":"),
        ).encode("utf-8")
        await send(
            {
                "type": "http.response.start",
                "status": 413,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(payload)).encode("ascii")),
                ],
            }
        )
        await send({"type": "http.response.body", "body": payload})


class _BodyTooLarge(Exception):
    pass
