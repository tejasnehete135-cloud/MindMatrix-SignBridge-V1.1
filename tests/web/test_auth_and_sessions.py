from datetime import UTC, datetime, timedelta

from backend.auth.passwords import hash_password
from backend.db.repositories.users_repo import create_user
from backend.web.sessions import SESSION_COOKIE


def _csrf(client):
    response = client.get("/api/csrf")
    assert response.status_code == 200
    return {"X-CSRF-Token": response.json()["data"]["token"]}


def _register(client, *, email="user@example.com", password="correct-horse-42"):
    response = client.post(
        "/api/auth/register",
        json={"name": "Test User", "email": email, "password": password},
        headers=_csrf(client),
    )
    assert response.status_code == 200
    return response


def test_register_login_logout_and_session_rotation(web_client):
    client, database = web_client
    registered = _register(client)
    assert registered.json()["ok"] is True
    original_cookie = client.cookies.get(SESSION_COOKIE)
    assert original_cookie
    assert "httponly" in registered.headers["set-cookie"].lower()

    with database.connect() as connection:
        original_count = connection.execute(
            "SELECT COUNT(*) FROM web_sessions"
        ).fetchone()[0]
    assert original_count == 1

    logged_in = client.post(
        "/api/auth/login",
        json={"email": "USER@example.com", "password": "correct-horse-42"},
        headers=_csrf(client),
    )
    assert logged_in.status_code == 200
    rotated_cookie = client.cookies.get(SESSION_COOKIE)
    assert rotated_cookie and rotated_cookie != original_cookie
    assert client.get("/api/profile").status_code == 200

    with database.connect() as connection:
        hashes = connection.execute("SELECT token_hash FROM web_sessions").fetchall()
    assert len(hashes) == 1

    logged_out = client.post("/api/auth/logout", headers=_csrf(client))
    assert logged_out.json() == {"ok": True, "data": {"loggedOut": True}}
    assert client.get("/api/profile").status_code == 401
    with database.connect() as connection:
        assert (
            connection.execute("SELECT COUNT(*) FROM web_sessions").fetchone()[0] == 0
        )


def test_generic_registration_error_and_wrong_password(web_client):
    client, _database = web_client
    _register(client)
    duplicate = client.post(
        "/api/auth/register",
        json={
            "name": "Another",
            "email": "user@example.com",
            "password": "different-pass-44",
        },
        headers=_csrf(client),
    )
    assert duplicate.status_code == 400
    assert duplicate.json()["error"]["code"] == "REGISTRATION_FAILED"
    assert "email" not in duplicate.json()["error"]["message"].lower()

    wrong_password = client.post(
        "/api/auth/login",
        json={"email": "absent@example.com", "password": "incorrect-password"},
        headers=_csrf(client),
    )
    assert wrong_password.status_code == 401
    assert wrong_password.json()["error"]["code"] == "INVALID_CREDENTIALS"
    assert wrong_password.json()["error"]["message"] == "Incorrect email or password."


def test_csrf_required_for_mutations_and_rejects_bad_origin(web_client):
    client, _database = web_client
    missing = client.post(
        "/api/auth/register",
        json={"name": "User", "email": "new@example.com", "password": "long-pass-12"},
    )
    assert missing.status_code == 403
    assert missing.json()["error"]["code"] == "CSRF_INVALID"

    headers = _csrf(client)
    invalid = client.post(
        "/api/auth/register",
        json={"name": "User", "email": "new@example.com", "password": "long-pass-12"},
        headers={**headers, "Origin": "https://evil.example"},
    )
    assert invalid.status_code == 403
    assert invalid.json()["error"]["code"] == "CSRF_INVALID"


def test_expired_session_is_rejected(web_client):
    client, database = web_client
    _register(client)
    expires_at = (datetime.now(UTC) - timedelta(seconds=1)).isoformat()
    with database.connect() as connection:
        connection.execute(
            "UPDATE web_sessions SET expires_at=?",
            (expires_at,),
        )
    response = client.get("/api/profile")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "NO_SESSION"


def test_old_argon2_hash_can_log_in(web_client):
    client, database = web_client
    password_hash = hash_password("legacy-password-55")
    user_id = create_user(database, "Legacy User", "legacy@example.com", password_hash)
    assert user_id

    response = client.post(
        "/api/auth/login",
        json={"email": "legacy@example.com", "password": "legacy-password-55"},
        headers=_csrf(client),
    )
    assert response.status_code == 200
    assert response.json()["data"]["userId"] == user_id


def test_guest_sessions_are_distinct_and_user_can_delete_account_data(web_client):
    client_a, database = web_client
    from fastapi.testclient import TestClient

    client_b = TestClient(client_a.app)
    guest_a = client_a.post("/api/auth/guest", headers=_csrf(client_a))
    guest_b = client_b.post("/api/auth/guest", headers=_csrf(client_b))
    assert guest_a.status_code == 200
    assert guest_b.status_code == 200
    assert guest_a.json()["data"]["userId"] != guest_b.json()["data"]["userId"]
    client_b.close()

    _register(client_a, email="delete-me@example.com")
    response = client_a.request(
        "DELETE",
        "/api/profile/data",
        json={"confirm": True, "password": "correct-horse-42"},
        headers=_csrf(client_a),
    )
    assert response.status_code == 200
    assert response.json()["data"]["deleted"] is True
    assert client_a.get("/api/profile").status_code == 401
    with database.connect() as connection:
        assert (
            connection.execute(
                "SELECT COUNT(*) FROM users WHERE email='delete-me@example.com'"
            ).fetchone()[0]
            == 0
        )


def test_registration_rate_limit_is_enforced(web_client):
    client, _database = web_client
    last_response = None
    for _index in range(6):
        last_response = client.post(
            "/api/auth/register",
            json={
                "name": "New User",
                "email": "throttle-register@example.com",
                "password": "valid-password-99",
            },
            headers=_csrf(client),
        )
    assert last_response.status_code == 429
    assert last_response.json()["error"]["code"] == "TOO_MANY_ATTEMPTS"


def test_invalid_and_oversized_api_requests_use_standard_envelope(web_client):
    client, _database = web_client
    invalid = client.post(
        "/api/auth/register",
        json={"name": "x" * 1000, "email": "bad", "password": "x"},
        headers=_csrf(client),
    )
    assert invalid.status_code == 422
    assert invalid.json()["error"]["code"] == "VALIDATION"

    large = client.post(
        "/api/auth/register",
        content=b"x" * (1_048_577),
        headers={"content-type": "application/json"},
    )
    assert large.status_code == 413
    assert large.json()["error"]["code"] == "REQUEST_TOO_LARGE"
