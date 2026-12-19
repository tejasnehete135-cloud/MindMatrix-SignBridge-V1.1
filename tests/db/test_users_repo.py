import sqlite3
import tempfile
from pathlib import Path

import pytest

from backend.db.database import Database
from backend.db.repositories.users_repo import (
    create_guest,
    create_user,
    delete_user,
    find_by_email,
)


def test_create_duplicate_case_insensitive_guest_and_cascade():
    with tempfile.TemporaryDirectory() as directory:
        db = Database(Path(directory) / "test.db")
        create_user(db, "One", "User@example.com", "hash")
        with pytest.raises(sqlite3.IntegrityError):
            create_user(db, "Two", "user@example.com", "hash")
        guest_id = create_guest(db)
        assert find_by_email(db, "user@example.com")["display_name"] == "One"
        delete_user(db, guest_id)
        assert not find_by_email(db, "guest@example.com")
