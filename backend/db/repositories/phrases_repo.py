def list_phrases(db, user_id, language):
    with db.connect() as connection:
        rows = connection.execute(
            "SELECT id, text, language, created_at FROM phrases "
            "WHERE user_id = ? AND language = ? ORDER BY id",
            (user_id, language),
        ).fetchall()
        return [dict(row) for row in rows]


def add_phrase(db, user_id, text, language, limit=20):
    with db.connect() as connection:
        connection.execute("BEGIN IMMEDIATE")
        count = connection.execute(
            "SELECT COUNT(*) FROM phrases WHERE user_id = ?",
            (user_id,),
        ).fetchone()[0]
        if count >= limit:
            return None
        cursor = connection.execute(
            "INSERT INTO phrases (user_id, text, language) VALUES (?, ?, ?)",
            (user_id, text, language),
        )
        row = connection.execute(
            "SELECT id, text, language, created_at FROM phrases WHERE id = ?",
            (cursor.lastrowid,),
        ).fetchone()
        return dict(row)


def delete_phrase(db, user_id, phrase_id):
    with db.connect() as connection:
        cursor = connection.execute(
            "DELETE FROM phrases WHERE id = ? AND user_id = ?",
            (phrase_id, user_id),
        )
        return cursor.rowcount > 0
