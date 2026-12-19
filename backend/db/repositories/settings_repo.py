from json import dumps


def get_settings(db, user_id):
    with db.connect() as connection:
        rows = connection.execute(
            "SELECT key, value FROM settings WHERE user_id = ?",
            (user_id,),
        ).fetchall()
        result = {}
        for row in rows:
            try:
                import json

                result[row["key"]] = json.loads(row["value"])
            except (json.JSONDecodeError, ValueError):
                result[row["key"]] = row["value"]
        return result


def save_settings(db, user_id, values):
    with db.connect() as connection:
        connection.executemany(
            "INSERT INTO settings (user_id, key, value) "
            "VALUES (?, ?, ?) "
            "ON CONFLICT(user_id, key) DO UPDATE SET value = excluded.value",
            [
                (user_id, key, dumps(value, ensure_ascii=False))
                for key, value in values.items()
            ],
        )
