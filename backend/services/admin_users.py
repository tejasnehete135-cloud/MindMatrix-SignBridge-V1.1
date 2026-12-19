import sqlite3

from backend.infra.paths import app_data_dir


def promote_existing_user(email):
    normalized = email.strip().lower()
    if not normalized or len(normalized) > 254:
        raise ValueError("Provide a valid existing account email.")
    database_path = app_data_dir() / "signbridge.db"
    connection = sqlite3.connect(database_path)
    try:
        cursor = connection.execute(
            "UPDATE users SET role = 'admin' WHERE email = ? COLLATE NOCASE",
            (normalized,),
        )
        if cursor.rowcount != 1:
            raise LookupError("No account with that email exists.")
        connection.commit()
    finally:
        connection.close()
