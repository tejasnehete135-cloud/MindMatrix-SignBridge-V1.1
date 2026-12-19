from pathlib import Path

from fastapi.testclient import TestClient

from backend.auth.session_store import SessionStore
from backend.bridge.profile_api import ProfileApi
from backend.bridge.sentence_api import SentenceApi
from backend.db.repositories.model_registry_repo import register_model_version
from backend.db.repositories.settings_repo import save_settings
from backend.services.llm_client import LLMClient

ROOT = Path(__file__).resolve().parents[2]


def _csrf(client):
    return {"X-CSRF-Token": client.get("/api/csrf").json()["data"]["token"]}


def _register(client, email):
    response = client.post(
        "/api/auth/register",
        json={"name": "Test User", "email": email, "password": "valid-password-88"},
        headers=_csrf(client),
    )
    assert response.status_code == 200
    return response.json()["data"]["userId"]


def test_health_static_files_and_api_docs(web_client):
    client, _database = web_client
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["data"]["migrationVersion"] == 8
    assert client.get("/api/app-info").json()["platform"] == "web"
    assert client.get("/api/docs").status_code == 200
    assert client.get("/").status_code == 200
    assert client.get("/api/health").headers["x-content-type-options"] == "nosniff"


def test_profile_preferences_history_practice_and_phrases_are_user_scoped(web_client):
    client_a, database = web_client
    client_b = TestClient(client_a.app)
    user_a = _register(client_a, "owner@example.com")
    _register(client_b, "other@example.com")

    saved_profile = client_a.put(
        "/api/profile",
        json={
            "communicationNeeds": ["hearing"],
            "preferredLanguages": ["hi"],
            "onboardingStep": "complete",
        },
        headers=_csrf(client_a),
    )
    assert saved_profile.status_code == 200
    assert client_b.get("/api/profile").json()["data"]["preferredLanguages"] == ["en"]
    settings = client_a.put(
        "/api/settings",
        json={"values": {"outLang": "hi"}},
        headers=_csrf(client_a),
    )
    assert settings.status_code == 200
    assert client_a.get("/api/settings").json()["data"]["outLang"] == "hi"
    assert client_b.get("/api/settings").json()["data"].get("outLang") is None

    preferences = client_a.put(
        "/api/preferences",
        json={"values": {"history_opt_in": True, "larger_text": True}},
        headers=_csrf(client_a),
    )
    assert preferences.status_code == 200
    assert preferences.json()["data"]["larger_text"] is True
    assert client_b.get("/api/preferences").json()["data"]["larger_text"] is False

    history = client_a.post(
        "/api/history",
        json={
            "recognized_signs": ["Hello"],
            "compiled_sentence": "Hello there",
            "started_at": "2026-01-01T10:00:00Z",
            "ended_at": "2026-01-01T10:01:00Z",
        },
        headers=_csrf(client_a),
    )
    assert history.status_code == 200
    history_id = history.json()["data"]["sessionId"]
    assert client_a.get("/api/history").json()["data"]["sessions"]
    assert client_b.get("/api/history").json()["data"]["sessions"] == []
    assert (
        client_b.get("/api/history/export?format=json").json()["data"]["sessionCount"]
        == 0
    )
    assert (
        client_b.delete(
            f"/api/history/{history_id}",
            headers=_csrf(client_b),
        ).json()["data"]["deleted"]
        is False
    )
    assert client_a.get("/api/history").json()["data"]["sessions"]

    practice = client_a.post(
        "/api/practice/attempts",
        json={
            "prompt_label": "Hello",
            "recognized_label": "Hello",
            "confidence": 0.91,
        },
        headers=_csrf(client_a),
    )
    assert practice.status_code == 200
    assert client_b.get("/api/practice").json()["data"]["attempts"] == []

    phrase = client_a.post(
        "/api/phrases",
        json={"text": "Good morning", "language": "en"},
        headers=_csrf(client_a),
    )
    assert phrase.status_code == 200
    assert client_a.get("/api/phrases?language=en").json()["data"]["custom"]
    assert client_b.get("/api/phrases?language=en").json()["data"]["custom"] == []

    feedback = client_a.post(
        "/api/feedback",
        json={"note": "The learning flow is clear."},
        headers=_csrf(client_a),
    )
    assert feedback.status_code == 200
    with database.connect() as connection:
        feedback_row = connection.execute(
            "SELECT user_id, note FROM feedback_notes"
        ).fetchone()
    assert feedback_row["user_id"] == user_a
    assert feedback_row["note"] == "The learning flow is clear."
    client_b.close()


def test_dataset_admin_authorization_and_shared_catalog(web_client):
    client, database = web_client
    user_id = _register(client, "dataset-user@example.com")
    assert client.get("/api/datasets").status_code == 403
    with database.connect() as connection:
        connection.execute("UPDATE users SET role='admin' WHERE id=?", (user_id,))

    created = client.post(
        "/api/datasets",
        json={"identifier": "stage1", "name": "Stage One"},
        headers=_csrf(client),
    )
    assert created.status_code == 200
    dataset_id = created.json()["data"]["id"]
    category = client.post(
        f"/api/datasets/{dataset_id}/categories",
        json={"identifier": "hello", "label": "Hello"},
        headers=_csrf(client),
    )
    assert category.status_code == 200
    assert client.get(f"/api/datasets/{dataset_id}").status_code == 200


def test_dataset_collection_review_export_and_path_redaction(
    web_client, tmp_path, monkeypatch
):
    client, database = web_client
    user_id = _register(client, "dataset-lifecycle@example.com")
    with database.connect() as connection:
        connection.execute("UPDATE users SET role='admin' WHERE id=?", (user_id,))
    monkeypatch.setattr(
        "backend.dataset.service.app_data_dir",
        lambda _name: tmp_path / "app-data",
    )
    headers = _csrf(client)
    dataset_id = client.post(
        "/api/datasets",
        json={"identifier": "lifecycle", "name": "Lifecycle test"},
        headers=headers,
    ).json()["data"]["id"]
    duplicate = client.post(
        "/api/datasets",
        json={"identifier": "lifecycle", "name": "Duplicate"},
        headers=_csrf(client),
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "CONFLICT"
    category_id = client.post(
        f"/api/datasets/{dataset_id}/categories",
        json={"identifier": "hello", "label": "Hello"},
        headers=_csrf(client),
    ).json()["data"]["id"]
    unused_category = client.post(
        f"/api/datasets/{dataset_id}/categories",
        json={"identifier": "unused", "label": "Help"},
        headers=_csrf(client),
    ).json()["data"]["id"]
    assert (
        client.patch(
            f"/api/datasets/{dataset_id}",
            json={"name": "Updated lifecycle"},
            headers=_csrf(client),
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/dataset-categories/{unused_category}",
            json={"description": "Unused category"},
            headers=_csrf(client),
        ).status_code
        == 200
    )
    assert (
        client.delete(
            f"/api/dataset-categories/{unused_category}",
            headers=_csrf(client),
        ).json()["data"]["deleted"]
        is True
    )
    assert client.get(f"/api/datasets/{dataset_id}/categories").status_code == 200

    collection = client.post(
        f"/api/datasets/{dataset_id}/collections",
        json={"category_id": category_id},
        headers=_csrf(client),
    ).json()["data"]
    session_uuid = collection["sessionUuid"]
    invalid_sample = client.post(
        f"/api/datasets/{dataset_id}/collections/{session_uuid}/samples",
        json={
            "category_id": category_id,
            "handedness": "Right",
            "features": [6.0] * 63,
        },
        headers=_csrf(client),
    )
    assert invalid_sample.status_code == 422
    assert invalid_sample.json()["error"]["code"] == "VALIDATION"
    sample = client.post(
        f"/api/datasets/{dataset_id}/collections/{session_uuid}/samples",
        json={
            "category_id": category_id,
            "handedness": "Right",
            "features": [0.0] * 63,
        },
        headers=_csrf(client),
    )
    assert sample.status_code == 200
    sample_id = sample.json()["data"]["sample"]["id"]
    assert client.get(f"/api/datasets/{dataset_id}/samples").status_code == 200
    assert client.get(f"/api/datasets/{dataset_id}/quality").status_code == 200
    assert (
        client.patch(
            f"/api/dataset-samples/{sample_id}/review",
            json={"action": "approved"},
            headers=_csrf(client),
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/datasets/{dataset_id}/exports",
            json={
                "train_ratio": 70,
                "validation_ratio": 15,
                "test_ratio": 15,
                "seed": 12,
            },
            headers=_csrf(client),
        ).status_code
        == 200
    )
    exports = client.get(f"/api/datasets/{dataset_id}/exports").json()["data"]
    assert exports["exports"]
    assert "output_dir" not in exports["exports"][0]
    stopped = client.post(
        f"/api/datasets/{dataset_id}/collections/{session_uuid}/stop",
        headers=_csrf(client),
    )
    assert stopped.status_code == 200


def test_model_registry_responses_redact_paths_and_report_missing_artifact(web_client):
    client, database = web_client
    user_id = _register(client, "models@example.com")
    model_id, _model_uuid = register_model_version(
        database,
        run_id=None,
        version="test-record-only",
        dataset_version="no-dataset",
        dataset_checksum="no-checksum",
        labels=["Hello"],
        feature_schema_version="phase8-63-v1",
        hyperparameters={},
        metrics={},
        onnx_path=r"C:\private\models\missing\static_model.onnx",
    )
    listed = client.get("/api/models").json()["data"]["models"]
    assert listed
    assert "onnx_path" not in listed[0]
    metrics = client.get(f"/api/models/{model_id}/metrics").json()["data"]
    assert "onnx_path" not in metrics
    with database.connect() as connection:
        connection.execute("UPDATE users SET role='admin' WHERE id=?", (user_id,))
    activated = client.put(
        "/api/models/active",
        json={"model_version_id": model_id},
        headers=_csrf(client),
    )
    assert activated.status_code == 503
    assert activated.json()["error"]["code"] == "MODEL_UNAVAILABLE"


def test_api_keeps_existing_profile_and_sentence_service_envelopes(web_client):
    client, database = web_client
    user_id = _register(client, "contract@example.com")
    session_store = SessionStore()
    session_store.create(user_id, False, "user")

    profile_result = client.get("/api/profile").json()
    assert profile_result == ProfileApi(database, session_store).get_profile()

    sentence_result = client.post(
        "/api/sentence/build",
        json={"words": ["Hello"], "options": {"language": "en", "useLlm": False}},
        headers=_csrf(client),
    ).json()
    expected_sentence = SentenceApi(database, session_store).build_sentence(
        ["Hello"],
        {"language": "en", "useLlm": False},
    )
    assert sentence_result == expected_sentence


def test_sentence_builder_falls_back_when_local_llm_is_unavailable(
    web_client,
    monkeypatch,
):
    client, database = web_client
    user_id = _register(client, "llm-fallback@example.com")
    save_settings(database, user_id, {"llm_enabled": True})

    def unavailable(_self, _words, _language, _rules_text):
        return None, "llm_unavailable"

    monkeypatch.setattr(LLMClient, "polish", unavailable)
    response = client.post(
        "/api/sentence/build",
        json={"words": ["Hello"], "options": {"language": "en", "useLlm": True}},
        headers=_csrf(client),
    )
    assert response.status_code == 200
    assert response.json()["data"]["source"] == "rules"
    assert response.json()["data"]["fallback_reason"] == "llm_unavailable"


def test_login_rate_limit_is_enforced(web_client):
    client, _database = web_client
    last_response = None
    for _ in range(6):
        last_response = client.post(
            "/api/auth/login",
            json={"email": "throttle@example.com", "password": "wrong-password"},
            headers=_csrf(client),
        )
    assert last_response.status_code == 429
    assert last_response.json()["error"]["code"] == "TOO_MANY_ATTEMPTS"


def test_every_non_public_api_endpoint_has_server_side_auth_dependency(web_client):
    client, _database = web_client
    public_paths = {
        "/api/docs",
        "/api/openapi.json",
        "/api/csrf",
        "/api/app-info",
        "/api/health",
        "/api/auth/register",
        "/api/auth/login",
        "/api/auth/guest",
        "/api/auth/logout",
        "/api/system/open-external-url",
    }

    def dependency_names(dependant):
        names = set()
        for child in dependant.dependencies:
            if child.call:
                names.add(child.call.__name__)
            names.update(dependency_names(child))
        return names

    for route in client.app.routes:
        if not route.path.startswith("/api/") or route.path in public_paths:
            continue
        names = dependency_names(route.dependant)
        assert {"require_user", "require_admin"} & names, route.path
