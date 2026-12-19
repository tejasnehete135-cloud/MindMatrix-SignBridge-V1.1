import json


def create_user(db, display_name, email, password_hash):
    with db.connect() as connection:
        cursor = connection.execute(
            "INSERT INTO users (display_name, email, password_hash) VALUES (?, ?, ?)",
            (display_name, email.lower(), password_hash),
        )
        return cursor.lastrowid


def create_guest(db):
    with db.connect() as connection:
        cursor = connection.execute(
            "INSERT INTO users (display_name, is_guest, onboarding_step) "
            "VALUES (?, 1, 'disability')",
            ("Guest",),
        )
        return cursor.lastrowid


def latest_guest_id(db):
    with db.connect() as connection:
        row = connection.execute(
            "SELECT id FROM users WHERE is_guest = 1 ORDER BY id DESC LIMIT 1"
        ).fetchone()
        return row["id"] if row else None


def find_by_email(db, email):
    with db.connect() as connection:
        row = connection.execute(
            "SELECT * FROM users WHERE email = ? COLLATE NOCASE",
            (email.lower(),),
        ).fetchone()
        return dict(row) if row else None


def get_user(db, user_id):
    with db.connect() as connection:
        row = connection.execute(
            "SELECT * FROM users WHERE id = ?", (user_id,)
        ).fetchone()
        return dict(row) if row else None


def save_profile(db, user_id, fields):
    with db.connect() as connection:
        if "communicationNeeds" in fields:
            needs = fields["communicationNeeds"]
            connection.execute(
                "UPDATE users SET needs_hearing = ?, needs_speech = ? WHERE id = ?",
                (int("hearing" in needs), int("speech" in needs), user_id),
            )
        if "communicationNotes" in fields:
            connection.execute(
                "UPDATE users SET needs_notes = ? WHERE id = ?",
                (fields["communicationNotes"], user_id),
            )
        if "preferredLanguages" in fields:
            connection.execute(
                "UPDATE users SET languages = ? WHERE id = ?",
                (
                    json.dumps(fields["preferredLanguages"], ensure_ascii=False),
                    user_id,
                ),
            )
        if "onboardingStep" in fields:
            connection.execute(
                "UPDATE users SET onboarding_step = ? WHERE id = ?",
                (fields["onboardingStep"], user_id),
            )


def delete_user(db, user_id):
    with db.connect() as connection:
        connection.execute("DELETE FROM users WHERE id = ?", (user_id,))
