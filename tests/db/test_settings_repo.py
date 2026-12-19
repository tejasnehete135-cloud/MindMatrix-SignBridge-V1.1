from backend.db.database import Database
from backend.db.repositories.settings_repo import get_settings, save_settings
from backend.db.repositories.users_repo import create_user


def test_settings_are_saved_and_loaded_per_user(tmp_path):
    db = Database(tmp_path / "settings.db")
    first = create_user(db, "One", "one@example.com", "hash")
    second = create_user(db, "Two", "two@example.com", "hash")

    save_settings(db, first, {"outLang": "hi", "auto_speak": False})
    save_settings(db, second, {"outLang": "mr"})

    assert get_settings(db, first) == {"outLang": "hi", "auto_speak": False}
    assert get_settings(db, second) == {"outLang": "mr"}
