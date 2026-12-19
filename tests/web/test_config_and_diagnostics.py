import pytest

from backend.services.llm_client import LLMClient
from backend.web.config import WebConfig

_WEB_ENV = (
    "APP_ENV",
    "PUBLIC_BASE_URL",
    "ALLOWED_ORIGINS",
    "COOKIE_SECURE",
    "DATABASE_URL",
    "SECRET_KEY",
    "SESSION_TTL",
    "LOG_LEVEL",
    "WEB_MAX_REQUEST_BYTES",
)


def test_web_config_local_defaults_and_production_secret_requirement(monkeypatch):
    for key in _WEB_ENV:
        monkeypatch.delenv(key, raising=False)
    config = WebConfig.from_env()
    assert config.public_base_url == "http://localhost:8000"
    assert config.cookie_secure is False
    assert config.allowed_origins == frozenset({"http://localhost:8000"})
    assert len(config.secret_key) >= 32

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("SECRET_KEY", raising=False)
    with pytest.raises(ValueError, match="SECRET_KEY is required"):
        WebConfig.from_env()


def test_web_config_rejects_malformed_origin_and_session_ttl(monkeypatch):
    for key in _WEB_ENV:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("PUBLIC_BASE_URL", "http://localhost:bad")
    with pytest.raises(ValueError, match="invalid port"):
        WebConfig.from_env()

    monkeypatch.setenv("PUBLIC_BASE_URL", "http://localhost:8000")
    monkeypatch.setenv("SESSION_TTL", "1")
    with pytest.raises(ValueError, match="SESSION_TTL"):
        WebConfig.from_env()


def test_diagnostics_is_read_only_and_reports_missing_model_without_network(
    web_client,
    monkeypatch,
):
    client, database = web_client
    csrf = client.get("/api/csrf").json()["data"]["token"]
    response = client.post(
        "/api/auth/register",
        json={
            "name": "Diagnostic User",
            "email": "diagnostics@example.com",
            "password": "valid-password-77",
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 200

    def offline_status(self, timeout=1.0):
        return {"reachable": False}

    monkeypatch.setattr(LLMClient, "health_check", offline_status)
    tables = (
        "platform_preferences",
        "recognition_history_sessions",
        "practice_attempts",
        "feedback_notes",
        "web_sessions",
    )
    with database.connect() as connection:
        before = {
            table: connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in tables
        }

    diagnostics = client.get("/api/diagnostics")
    assert diagnostics.status_code == 200
    data = diagnostics.json()["data"]
    assert data["camera"] == "unknown"
    assert data["model"]["loaded"] is False
    assert data["lmStudio"]["reachable"] is False

    with database.connect() as connection:
        after = {
            table: connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in tables
        }
    assert after == before


def test_history_exports_support_json_csv_and_text(web_client):
    client, _database = web_client
    csrf = client.get("/api/csrf").json()["data"]["token"]
    response = client.post(
        "/api/auth/register",
        json={
            "name": "History User",
            "email": "history-export@example.com",
            "password": "valid-password-77",
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 200
    headers = {"X-CSRF-Token": client.get("/api/csrf").json()["data"]["token"]}
    client.put(
        "/api/preferences",
        json={"values": {"history_opt_in": True}},
        headers=headers,
    )
    client.post(
        "/api/history",
        json={
            "recognized_signs": ["Hello"],
            "compiled_sentence": "Hello there",
            "started_at": "2026-02-01T10:00:00Z",
            "ended_at": "2026-02-01T10:01:00Z",
        },
        headers={"X-CSRF-Token": client.get("/api/csrf").json()["data"]["token"]},
    )

    for export_format in ("json", "csv", "txt"):
        exported = client.get(f"/api/history/export?format={export_format}")
        assert exported.status_code == 200
        payload = exported.json()["data"]
        assert payload["format"] == export_format
        assert payload["sessionCount"] == 1
        assert "Hello" in payload["content"]
