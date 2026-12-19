import os
import secrets
from dataclasses import dataclass
from urllib.parse import urlsplit


def _boolean(name, default):
    value = os.environ.get(name)
    if value is None:
        return default
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"{name} must be a boolean value.")


@dataclass(frozen=True)
class WebConfig:
    app_env: str
    public_base_url: str
    allowed_origins: frozenset[str]
    cookie_secure: bool
    database_url: str
    secret_key: str
    session_ttl: int
    log_level: str
    max_request_bytes: int = 1_048_576
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    llm_base_url: str = "http://localhost:1234"
    llm_api_key: str = ""
    llm_model: str = ""

    @classmethod
    def from_env(cls):
        app_env = os.environ.get("APP_ENV", "development").strip().lower()
        if app_env not in {"development", "test", "production"}:
            raise ValueError("APP_ENV must be development, test, or production.")

        public_base_url = os.environ.get(
            "PUBLIC_BASE_URL",
            "http://localhost:8000",
        ).rstrip("/")
        parsed = urlsplit(public_base_url)
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("PUBLIC_BASE_URL must be an HTTP(S) origin.")
        try:
            public_port = parsed.port
        except ValueError as exc:
            raise ValueError("PUBLIC_BASE_URL has an invalid port.") from exc
        if public_port is not None and not 1 <= public_port <= 65535:
            raise ValueError("PUBLIC_BASE_URL port must be between 1 and 65535.")

        default_secure = parsed.scheme == "https" and parsed.hostname not in {
            "localhost",
            "127.0.0.1",
            "::1",
        }
        cookie_secure = _boolean("COOKIE_SECURE", default_secure)

        origin_values = os.environ.get("ALLOWED_ORIGINS", "").strip()
        if origin_values:
            origins = frozenset(
                value.strip().rstrip("/")
                for value in origin_values.split(",")
                if value.strip()
            )
        else:
            origins = frozenset({public_base_url})
        for origin in origins:
            candidate = urlsplit(origin)
            if (
                candidate.scheme not in {"http", "https"}
                or not candidate.hostname
                or candidate.path not in {"", "/"}
                or candidate.query
                or candidate.fragment
            ):
                raise ValueError("ALLOWED_ORIGINS must contain HTTP(S) origins.")
            try:
                origin_port = candidate.port
            except ValueError as exc:
                raise ValueError("ALLOWED_ORIGINS contains an invalid port.") from exc
            if origin_port is not None and not 1 <= origin_port <= 65535:
                raise ValueError("ALLOWED_ORIGINS ports must be between 1 and 65535.")

        database_url = os.environ.get(
            "DATABASE_URL",
            "sqlite:///./data/signbridge-web.db",
        )
        if not database_url.startswith(("sqlite:///", "postgresql://", "postgres://")):
            raise ValueError("DATABASE_URL must use SQLite or PostgreSQL.")

        api_host = os.environ.get("API_HOST", "0.0.0.0").strip()
        if not api_host:
            raise ValueError("API_HOST must not be empty.")
        try:
            api_port = int(os.environ.get("API_PORT", "8000"))
        except ValueError as exc:
            raise ValueError("API_PORT must be an integer.") from exc
        if not 1 <= api_port <= 65535:
            raise ValueError("API_PORT must be between 1 and 65535.")

        llm_base_url = os.environ.get(
            "LLM_BASE_URL",
            "http://localhost:1234",
        ).rstrip("/")
        llm_api_key = os.environ.get("LLM_API_KEY", "")
        llm_model = os.environ.get("LLM_MODEL", "")

        secret_key = os.environ.get("SECRET_KEY", "")
        if not secret_key:
            if app_env == "production":
                raise ValueError("SECRET_KEY is required when APP_ENV=production.")
            secret_key = secrets.token_urlsafe(48)
        if len(secret_key) < 32:
            raise ValueError("SECRET_KEY must contain at least 32 characters.")

        try:
            session_ttl = int(os.environ.get("SESSION_TTL", "604800"))
            max_request_bytes = int(os.environ.get("WEB_MAX_REQUEST_BYTES", "1048576"))
        except ValueError as exc:
            raise ValueError(
                "SESSION_TTL and WEB_MAX_REQUEST_BYTES must be integers."
            ) from exc
        if not 60 <= session_ttl <= 2_592_000:
            raise ValueError("SESSION_TTL must be between 60 and 2592000 seconds.")
        if not 1024 <= max_request_bytes <= 10_485_760:
            raise ValueError("WEB_MAX_REQUEST_BYTES must be between 1024 and 10485760.")

        log_level = os.environ.get("LOG_LEVEL", "INFO").upper()
        if log_level not in {"CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG"}:
            raise ValueError("LOG_LEVEL is invalid.")

        return cls(
            app_env=app_env,
            public_base_url=public_base_url,
            allowed_origins=origins,
            cookie_secure=cookie_secure,
            database_url=database_url,
            api_host=api_host,
            api_port=api_port,
            llm_base_url=llm_base_url,
            llm_api_key=llm_api_key,
            llm_model=llm_model,
            secret_key=secret_key,
            session_ttl=session_ttl,
            log_level=log_level,
            max_request_bytes=max_request_bytes,
        )

    @property
    def is_development(self):
        return self.app_env in {"development", "test"}

    @property
    def host(self):
        return self.api_host

    @property
    def port(self):
        return self.api_port
