from backend.db.database import Database
from backend.infra.paths import app_data_dir


def test_database_connection_enables_timeout_and_foreign_keys(tmp_path):
    database = Database(tmp_path / "reliability.db")
    with database.connect() as connection:
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert connection.execute("PRAGMA busy_timeout").fetchone()[0] == 5000
        assert (
            connection.execute("SELECT COUNT(*) FROM schema_version").fetchone()[0] >= 3
        )


def test_app_data_subdirectory_stays_under_configured_root(tmp_path, monkeypatch):
    monkeypatch.setenv("SIGNBRIDGE_DATA_DIR", str(tmp_path))

    export_directory = app_data_dir("dataset_exports")

    assert export_directory == tmp_path / "dataset_exports"
    assert export_directory.is_dir()


def test_app_data_subdirectory_rejects_path_traversal():
    import pytest

    with pytest.raises(ValueError, match="single name"):
        app_data_dir("../outside")
