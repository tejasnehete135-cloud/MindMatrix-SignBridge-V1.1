import shutil

import pytest

from backend.db.database import Database
from backend.db.repositories.users_repo import create_user
from scripts.import_desktop_db import import_database


def _seed_desktop_database(database):
    user_id = create_user(
        database,
        "Imported User",
        "imported@example.com",
        "argon2id$existing-hash",
    )
    with database.connect() as connection:
        connection.execute(
            "INSERT INTO settings (user_id, key, value) VALUES (?, ?, ?)",
            (user_id, "outLang", '"hi"'),
        )
        connection.execute(
            "INSERT INTO phrases (user_id, text, language) VALUES (?, ?, ?)",
            (user_id, "Namaste", "hi"),
        )
        connection.execute(
            "INSERT INTO platform_preferences (user_id, history_opt_in) VALUES (?, 1)",
            (user_id,),
        )
        connection.execute(
            "INSERT INTO feedback_notes (user_id, note) VALUES (?, ?)",
            (user_id, "Existing desktop feedback."),
        )
        connection.execute(
            "INSERT INTO web_sessions (token_hash, user_id, is_guest, expires_at) "
            "VALUES (?, ?, 0, ?)",
            ("do-not-import-this-session", user_id, "2099-01-01T00:00:00+00:00"),
        )
    return user_id


def test_importer_dry_run_real_import_and_idempotent_repeat(tmp_path):
    source_path = tmp_path / "desktop.db"
    target_path = tmp_path / "web.db"
    source = Database(source_path)
    user_id = _seed_desktop_database(source)
    target = Database(target_path)

    dry_run = import_database(source_path, target, dry_run=True)
    assert dry_run["dry_run"] is True
    assert dry_run["tables"]["users"]["source_rows"] == 1
    with target.connect() as connection:
        assert connection.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0

    first = import_database(source_path, target)
    assert first["tables"]["users"]["imported"] == 1
    assert first["tables"]["phrases"]["imported"] == 1
    assert first["tables"]["platform_preferences"]["imported"] == 1
    assert first["tables"]["feedback_notes"]["imported"] == 1
    assert "web_sessions" not in first["tables"]

    second = import_database(source_path, target)
    assert second["tables"]["users"]["unchanged"] == 1
    assert second["tables"]["settings"]["unchanged"] == 1
    assert second["tables"]["phrases"]["unchanged"] == 1
    assert second["tables"]["platform_preferences"]["unchanged"] == 1
    assert second["tables"]["feedback_notes"]["unchanged"] == 1

    with target.connect() as connection:
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
        assert connection.execute("SELECT id FROM users").fetchone()[0] == user_id
        assert (
            connection.execute("SELECT COUNT(*) FROM web_sessions").fetchone()[0] == 0
        )
        assert connection.execute("SELECT text FROM phrases").fetchone()[0] == "Namaste"


def test_migration_of_existing_database_copy_keeps_data_and_is_idempotent(tmp_path):
    original = tmp_path / "existing.db"
    copied = tmp_path / "existing-copy.db"
    database = Database(original)
    user_id = _seed_desktop_database(database)
    shutil.copy2(original, copied)

    migrated = Database(copied)
    with migrated.connect() as connection:
        assert (
            connection.execute(
                "SELECT email FROM users WHERE id=?", (user_id,)
            ).fetchone()[0]
            == "imported@example.com"
        )
        assert (
            connection.execute("SELECT MAX(version) FROM schema_version").fetchone()[0]
            == 8
        )
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []

    Database(copied)
    with migrated.connect() as connection:
        assert (
            connection.execute(
                "SELECT COUNT(*) FROM users WHERE id=?", (user_id,)
            ).fetchone()[0]
            == 1
        )


def test_importer_rolls_back_on_user_identity_conflict(tmp_path):
    source_path = tmp_path / "conflicting-source.db"
    source = Database(source_path)
    _seed_desktop_database(source)
    target = Database(tmp_path / "conflicting-target.db")
    create_user(
        target,
        "Different User",
        "different@example.com",
        "another-existing-hash",
    )

    with pytest.raises(ValueError, match="cross-user data mixing"):
        import_database(source_path, target)

    with target.connect() as connection:
        assert connection.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 1
        assert connection.execute("SELECT COUNT(*) FROM phrases").fetchone()[0] == 0
