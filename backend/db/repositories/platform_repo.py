import json
import uuid


def get_preferences(db, user_id):
    with db.connect() as connection:
        row = connection.execute(
            "SELECT * FROM platform_preferences WHERE user_id=?",
            (user_id,),
        ).fetchone()
        if not row:
            return {
                "recognition_confidence_display": 1,
                "sentence_auto_polish": 0,
                "ui_theme": "dark",
                "larger_text": 0,
                "high_contrast": 0,
                "reduced_motion": 0,
                "history_opt_in": 0,
            }
        return dict(row)


def save_preferences(db, user_id, values):
    with db.connect() as connection:
        connection.execute(
            "INSERT INTO platform_preferences "
            "(user_id, recognition_confidence_display, sentence_auto_polish, "
            "ui_theme, larger_text, high_contrast, reduced_motion, history_opt_in) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET "
            "recognition_confidence_display=excluded.recognition_confidence_display, "
            "sentence_auto_polish=excluded.sentence_auto_polish, "
            "ui_theme=excluded.ui_theme, larger_text=excluded.larger_text, "
            "high_contrast=excluded.high_contrast, "
            "reduced_motion=excluded.reduced_motion, "
            "history_opt_in=excluded.history_opt_in, "
            "updated_at=CURRENT_TIMESTAMP",
            (
                user_id,
                int(values["recognition_confidence_display"]),
                int(values["sentence_auto_polish"]),
                values["ui_theme"],
                int(values["larger_text"]),
                int(values["high_contrast"]),
                int(values["reduced_motion"]),
                int(values["history_opt_in"]),
            ),
        )
    return get_preferences(db, user_id)


def create_history_session(
    db, user_id, recognized_signs, sentence, started_at, ended_at
):
    session_uuid = uuid.uuid4().hex
    with db.connect() as connection:
        cursor = connection.execute(
            "INSERT INTO recognition_history_sessions "
            "(session_uuid, user_id, recognized_signs_json, "
            "compiled_sentence, started_at, ended_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                session_uuid,
                user_id,
                json.dumps(recognized_signs, ensure_ascii=False),
                sentence,
                started_at,
                ended_at,
            ),
        )
        return cursor.lastrowid


def list_history(db, user_id, limit=100):
    limit = min(max(int(limit), 1), 500)
    with db.connect() as connection:
        rows = connection.execute(
            "SELECT * FROM recognition_history_sessions "
            "WHERE user_id=? ORDER BY created_at DESC, id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            try:
                item["recognized_signs"] = json.loads(item["recognized_signs_json"])
            except json.JSONDecodeError:
                item["recognized_signs"] = []
            result.append(item)
        return result


def delete_history(db, user_id, session_id):
    with db.connect() as connection:
        cursor = connection.execute(
            "DELETE FROM recognition_history_sessions WHERE id=? AND user_id=?",
            (session_id, user_id),
        )
        return cursor.rowcount > 0


def save_practice_attempt(
    db,
    user_id,
    prompt_label,
    recognized_label,
    result,
    confidence,
):
    with db.connect() as connection:
        cursor = connection.execute(
            "INSERT INTO practice_attempts "
            "(user_id, prompt_label, recognized_label, result, confidence) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                user_id,
                prompt_label,
                recognized_label,
                result,
                confidence,
            ),
        )
        return cursor.lastrowid


def list_practice_attempts(db, user_id, limit=100):
    limit = min(max(int(limit), 1), 500)
    with db.connect() as connection:
        rows = connection.execute(
            "SELECT * FROM practice_attempts "
            "WHERE user_id=? ORDER BY attempted_at DESC, id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
        return [dict(row) for row in rows]


def save_feedback(db, user_id, note):
    with db.connect() as connection:
        cursor = connection.execute(
            "INSERT INTO feedback_notes (user_id, note) VALUES (?, ?)",
            (user_id, note),
        )
        return cursor.lastrowid


def list_practice_prompts(db):
    with db.connect() as connection:
        rows = connection.execute(
            "SELECT c.id, c.identifier, c.label, c.description, d.identifier "
            "AS dataset_identifier "
            "FROM dataset_categories c "
            "JOIN datasets d ON d.id=c.dataset_id "
            "WHERE c.status='active' "
            "ORDER BY c.label, c.identifier"
        ).fetchall()
        return [dict(row) for row in rows]
