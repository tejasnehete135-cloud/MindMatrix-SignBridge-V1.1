from backend.auth.session_store import SessionStore
from backend.db.database import Database
from backend.platform.service import PlatformService


def setup_platform(tmp_path):
    db = Database(tmp_path / "platform.db")
    with db.connect() as connection:
        connection.execute(
            "INSERT INTO users (display_name, email, is_guest, role) "
            "VALUES ('Test User', 'test@example.com', 0, 'user')"
        )
        connection.execute(
            "INSERT INTO users (display_name, email, is_guest, role) "
            "VALUES ('Other User', 'other@example.com', 0, 'user')"
        )
    sessions = SessionStore()
    sessions.create(1, False, "user")
    service = PlatformService(db, sessions)
    return db, sessions, service


def test_preferences_history_isolation_and_export(tmp_path):
    _db, sessions, service = setup_platform(tmp_path)

    saved = service.save_preferences(
        {
            "history_opt_in": True,
            "larger_text": True,
            "ui_theme": "light",
            "recognition_confidence_display": True,
            "sentence_auto_polish": False,
            "high_contrast": True,
            "reduced_motion": True,
        }
    )
    assert saved["ok"]
    assert saved["data"]["history_opt_in"] is True

    history = service.save_history_session(
        ["Hello", "Thank you"],
        "Hello, thank you.",
        "2026-12-19T10:00:00+00:00",
        "2026-12-19T10:00:10+00:00",
    )
    assert history["ok"]
    assert history["data"]["saved"] is True

    exported = service.export_history("json")
    assert exported["ok"]
    assert exported["data"]["sessionCount"] == 1

    sessions.create(2, False, "user")
    other = service.list_history()
    assert other["ok"]
    assert other["data"]["sessions"] == []

    sessions.create(1, False, "user")
    listed = service.list_history()
    assert len(listed["data"]["sessions"]) == 1
    assert service.delete_history(listed["data"]["sessions"][0]["id"])["data"][
        "deleted"
    ]


def test_history_opt_in_is_required(tmp_path):
    _db, _sessions, service = setup_platform(tmp_path)
    result = service.save_history_session(
        ["Hello"],
        "Hello.",
        "2026-12-19T10:00:00+00:00",
        "2026-12-19T10:00:10+00:00",
    )
    assert result["ok"]
    assert result["data"]["saved"] is False
    assert result["data"]["reason"] == "opt_in_disabled"


def test_practice_attempt_and_feedback_validation(tmp_path):
    _db, _sessions, service = setup_platform(tmp_path)
    matched = service.save_practice_attempt(
        "Hello",
        "Hello",
        0.96,
    )
    assert matched["ok"]
    assert matched["data"]["result"] == "matched"

    missed = service.save_practice_attempt(
        "Hello",
        "Water",
        0.75,
    )
    assert missed["ok"]
    assert missed["data"]["result"] == "missed"

    invalid = service.save_practice_attempt(
        "Hello",
        "Water",
        2.0,
    )
    assert not invalid["ok"]

    feedback = service.save_feedback("  Useful local feedback  ")
    assert feedback["ok"]
    assert not service.save_feedback("")["ok"]


def test_diagnostics_are_read_only_and_honest(tmp_path):
    _db, _sessions, service = setup_platform(tmp_path)
    result = service.get_diagnostics("unknown")
    assert result["ok"]
    data = result["data"]
    assert data["migrationVersion"] >= 7
    assert data["camera"] == "unknown"
    assert data["onnxRuntimeAvailable"] is True
    assert data["model"]["loaded"] is False
