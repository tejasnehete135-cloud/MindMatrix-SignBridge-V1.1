import shutil
import tempfile
from pathlib import Path

from backend.db.database import Database


def test_fresh_db_migrates_and_rerun_is_noop():
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "test.db"
        database = Database(path)
        with database.connect() as connection:
            assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
            assert (
                connection.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
            )
            version = connection.execute(
                "SELECT MAX(version) FROM schema_version"
            ).fetchone()[0]
        assert version == 8
        Database(path)
        with database.connect() as connection:
            count = connection.execute(
                "SELECT COUNT(*) FROM schema_version"
            ).fetchone()[0]
        assert count == 7


def test_existing_database_copy_accepts_phase10_migration(tmp_path):
    original = tmp_path / "original.db"
    copied = tmp_path / "copied.db"
    Database(original)
    shutil.copy2(original, copied)
    database = Database(copied)
    with database.connect() as connection:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        assert "model_runs" in tables
        assert "model_versions" in tables
        assert "model_metrics" in tables
        assert "active_model_pointer" in tables
        assert "platform_preferences" in tables
        assert "recognition_history_sessions" in tables
        assert "practice_attempts" in tables
        assert "feedback_notes" in tables
        assert "web_sessions" in tables
