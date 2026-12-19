from backend.db.database import Database
from backend.db.repositories.phrases_repo import (
    add_phrase,
    delete_phrase,
    list_phrases,
)
from backend.db.repositories.users_repo import create_guest, delete_user


def test_phrases_are_user_scoped_limited_and_deleted_with_user(tmp_path):
    db = Database(tmp_path / "phrases.db")
    first_user = create_guest(db)
    second_user = create_guest(db)

    phrase = add_phrase(db, first_user, "I need help", "en")
    assert phrase["text"] == "I need help"
    assert list_phrases(db, second_user, "en") == []
    assert not delete_phrase(db, second_user, phrase["id"])

    for index in range(19):
        assert add_phrase(db, first_user, f"Phrase {index}", "en")
    assert add_phrase(db, first_user, "Twenty-one", "en", limit=20) is None

    delete_user(db, first_user)
    with db.connect() as connection:
        assert (
            connection.execute(
                "SELECT COUNT(*) FROM phrases WHERE user_id = ?",
                (first_user,),
            ).fetchone()[0]
            == 0
        )
        assert connection.execute("SELECT COUNT(*) FROM phrases").fetchone()[0] == 0


def test_phrase_text_is_stored_as_data_not_sql(tmp_path):
    db = Database(tmp_path / "phrases.db")
    user_id = create_guest(db)
    injection = "'; DROP TABLE users;--"
    phrase = add_phrase(db, user_id, injection, "en")
    assert phrase["text"] == injection
    with db.connect() as connection:
        assert connection.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 1
        assert connection.execute("SELECT COUNT(*) FROM phrases").fetchone()[0] == 1
