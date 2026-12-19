from fastapi.testclient import TestClient

from backend.db.database import Database
from backend.web.app import create_app


class NoModel:
    def status(self):
        return {"loaded": False, "reason": "model_not_found"}


def test_website_serves_entry_and_dashboard(tmp_path):
    database = Database(tmp_path / "website.db")
    with TestClient(create_app(database=database, predictor=NoModel())) as client:
        assert client.get("/").status_code == 200
        assert "MindMatrix" in client.get("/").text
        assert client.get("/sign-to-text.html").status_code == 200
        assert client.get("/js/recognition_smoother.js").status_code == 200
        assert client.get("/api/health").json()["data"]["database"] == "ok"
