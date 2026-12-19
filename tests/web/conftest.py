import pytest
from fastapi.testclient import TestClient

from backend.db.database import Database
from backend.web.app import create_app
from backend.web.config import WebConfig


class EmptyPredictor:
    model_dir = None

    def status(self):
        return {
            "version": None,
            "vocabularyCount": 0,
            "loaded": False,
            "demo": False,
            "reason": "model_not_found",
        }

    def reload(self, _model_dir=None):
        return self.status()


@pytest.fixture
def web_client(tmp_path):
    database = Database(tmp_path / "web-test.db")
    config = WebConfig(
        app_env="test",
        public_base_url="http://localhost:8000",
        allowed_origins=frozenset({"http://localhost:8000"}),
        cookie_secure=False,
        database_url="sqlite:///./web-test.db",
        secret_key="test-secret-key-with-at-least-thirty-two-characters",
        session_ttl=300,
        log_level="WARNING",
        max_request_bytes=1_048_576,
    )
    app = create_app(config, database=database, predictor=EmptyPredictor())
    with TestClient(app) as client:
        yield client, database
