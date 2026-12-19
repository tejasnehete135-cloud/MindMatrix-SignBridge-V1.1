import csv
import io
import json
import unicodedata

from backend.db.repositories import platform_repo


def _error(code, message):
    return {"ok": False, "error": {"code": code, "message": message}}


def validate_text(value, maximum, field_name):
    return (
        isinstance(value, str)
        and 1 <= len(value.strip()) <= maximum
        and all(unicodedata.category(char) != "Cc" for char in value)
    ), field_name


class PlatformService:
    def __init__(self, db, sessions, predictor=None, sentence_service=None):
        self.db = db
        self.sessions = sessions
        self.predictor = predictor
        self.sentence_service = sentence_service

    def _current_user(self):
        session = self.sessions.get()
        if not session:
            return None
        return session

    def get_preferences(self):
        session = self._current_user()
        if not session:
            return _error("NO_SESSION", "No active session.")
        preferences = platform_repo.get_preferences(
            self.db,
            session["user_id"],
        )
        preferences["history_opt_in"] = bool(preferences["history_opt_in"])
        for key in (
            "recognition_confidence_display",
            "sentence_auto_polish",
            "larger_text",
            "high_contrast",
            "reduced_motion",
        ):
            preferences[key] = bool(preferences[key])
        return {"ok": True, "data": preferences}

    def save_preferences(self, values):
        session = self._current_user()
        if not session:
            return _error("NO_SESSION", "No active session.")
        if not isinstance(values, dict):
            return _error("VALIDATION", "Invalid preferences.")
        allowed = {
            "recognition_confidence_display",
            "sentence_auto_polish",
            "ui_theme",
            "larger_text",
            "high_contrast",
            "reduced_motion",
            "history_opt_in",
        }
        if set(values) - allowed:
            return _error("VALIDATION", "Invalid preference fields.")
        booleans = allowed - {"ui_theme"}
        for key in booleans:
            if key in values and (not isinstance(values[key], bool)):
                return _error("VALIDATION", f"{key} must be true or false.")
        if "ui_theme" in values and values["ui_theme"] not in {"dark", "light"}:
            return _error("VALIDATION", "Invalid theme.")
        current = platform_repo.get_preferences(
            self.db,
            session["user_id"],
        )
        merged = {**current, **values}
        merged = {
            key: (int(value) if key in booleans else value)
            for key, value in merged.items()
            if key in allowed
        }
        defaults = {
            "recognition_confidence_display": 1,
            "sentence_auto_polish": 0,
            "ui_theme": "dark",
            "larger_text": 0,
            "high_contrast": 0,
            "reduced_motion": 0,
            "history_opt_in": 0,
        }
        for key, value in defaults.items():
            merged.setdefault(key, value)
        saved = platform_repo.save_preferences(
            self.db,
            session["user_id"],
            merged,
        )
        for key in booleans:
            saved[key] = bool(saved[key])
        saved["history_opt_in"] = bool(saved["history_opt_in"])
        return {"ok": True, "data": saved}

    def save_history_session(
        self,
        recognized_signs,
        compiled_sentence,
        started_at,
        ended_at,
    ):
        session = self._current_user()
        if not session:
            return _error("NO_SESSION", "No active session.")
        preferences = platform_repo.get_preferences(
            self.db,
            session["user_id"],
        )
        if not preferences["history_opt_in"]:
            return {"ok": True, "data": {"saved": False, "reason": "opt_in_disabled"}}
        if not isinstance(recognized_signs, list):
            return _error("VALIDATION", "Recognized signs must be a list.")
        if len(recognized_signs) > 100:
            return _error("VALIDATION", "Recognition history is too long.")
        if any(
            not isinstance(sign, str) or not 1 <= len(sign.strip()) <= 40
            for sign in recognized_signs
        ):
            return _error("VALIDATION", "Invalid recognized sign.")
        if not isinstance(compiled_sentence, str):
            return _error("VALIDATION", "Invalid compiled sentence.")
        if len(compiled_sentence) > 1000:
            return _error("VALIDATION", "Compiled sentence is too long.")
        if not isinstance(started_at, str) or not isinstance(ended_at, str):
            return _error("VALIDATION", "Invalid session timestamps.")
        session_id = platform_repo.create_history_session(
            self.db,
            session["user_id"],
            [sign.strip() for sign in recognized_signs],
            compiled_sentence.strip(),
            started_at,
            ended_at,
        )
        return {
            "ok": True,
            "data": {
                "saved": True,
                "sessionId": session_id,
            },
        }

    def list_history(self, limit=100):
        session = self._current_user()
        if not session:
            return _error("NO_SESSION", "No active session.")
        return {
            "ok": True,
            "data": {
                "sessions": platform_repo.list_history(
                    self.db,
                    session["user_id"],
                    limit,
                )
            },
        }

    def delete_history(self, session_id):
        session = self._current_user()
        if not session:
            return _error("NO_SESSION", "No active session.")
        if not isinstance(session_id, int) or isinstance(session_id, bool):
            return _error("VALIDATION", "Invalid history session identifier.")
        deleted = platform_repo.delete_history(
            self.db,
            session["user_id"],
            session_id,
        )
        return {"ok": True, "data": {"deleted": deleted}}

    def export_history(self, format_name):
        session = self._current_user()
        if not session:
            return _error("NO_SESSION", "No active session.")
        if format_name not in {"json", "csv", "txt"}:
            return _error("VALIDATION", "Unsupported export format.")
        history = platform_repo.list_history(
            self.db,
            session["user_id"],
            limit=500,
        )
        if format_name == "json":
            content = json.dumps(
                {
                    "sessions": history,
                },
                ensure_ascii=False,
                indent=2,
            )
        elif format_name == "csv":
            buffer = io.StringIO()
            writer = csv.writer(buffer)
            writer.writerow(
                [
                    "id",
                    "started_at",
                    "ended_at",
                    "recognized_signs",
                    "compiled_sentence",
                ]
            )
            for item in history:
                writer.writerow(
                    [
                        item["id"],
                        item["started_at"],
                        item["ended_at"],
                        " | ".join(item["recognized_signs"]),
                        item["compiled_sentence"],
                    ]
                )
            content = buffer.getvalue()
        else:
            lines = []
            for item in history:
                lines.append(f"{item['started_at']} - {item['ended_at']}")
                lines.append("Signs: " + " | ".join(item["recognized_signs"]))
                lines.append("Sentence: " + item["compiled_sentence"])
                lines.append("")
            content = "\n".join(lines)
        return {
            "ok": True,
            "data": {
                "format": format_name,
                "content": content,
                "sessionCount": len(history),
            },
        }

    def list_practice_prompts(self):
        session = self._current_user()
        if not session:
            return _error("NO_SESSION", "No active session.")
        prompts = platform_repo.list_practice_prompts(self.db)
        attempts = platform_repo.list_practice_attempts(
            self.db,
            session["user_id"],
            limit=500,
        )
        return {
            "ok": True,
            "data": {
                "prompts": prompts,
                "attempts": attempts,
            },
        }

    def save_practice_attempt(
        self,
        prompt_label,
        recognized_label,
        confidence,
    ):
        session = self._current_user()
        if not session:
            return _error("NO_SESSION", "No active session.")
        valid_label = (
            isinstance(prompt_label, str)
            and 1 <= len(prompt_label.strip()) <= 40
            and all(unicodedata.category(char) != "Cc" for char in prompt_label)
        )
        if not valid_label:
            return _error("VALIDATION", "Invalid practice prompt.")
        if recognized_label is not None:
            if (
                not isinstance(recognized_label, str)
                or len(recognized_label.strip()) > 40
            ):
                return _error("VALIDATION", "Invalid recognition result.")
            result = (
                "matched"
                if recognized_label.strip().casefold()
                == prompt_label.strip().casefold()
                else "missed"
            )
        else:
            recognized_label = None
            result = "not_recognized"
        if confidence is not None:
            if (
                not isinstance(confidence, (int, float))
                or isinstance(confidence, bool)
                or not 0 <= confidence <= 1
            ):
                return _error("VALIDATION", "Invalid confidence.")
            confidence = float(confidence)
        attempt_id = platform_repo.save_practice_attempt(
            self.db,
            session["user_id"],
            prompt_label.strip(),
            recognized_label,
            result,
            confidence,
        )
        return {
            "ok": True,
            "data": {
                "attemptId": attempt_id,
                "result": result,
            },
        }

    def get_diagnostics(self, camera_status="unknown"):
        session = self._current_user()
        if not session:
            return _error("NO_SESSION", "No active session.")
        migration_version = 0
        with self.db.connect() as connection:
            row = connection.execute(
                "SELECT MAX(version) FROM schema_version"
            ).fetchone()
            migration_version = int(row[0] or 0)

        model_status = (
            self.predictor.status()
            if self.predictor is not None
            else {"loaded": False, "reason": "predictor_unavailable"}
        )
        onnx_runtime_available = False
        try:
            import importlib

            importlib.import_module("onnxruntime")
            onnx_runtime_available = True
        except (ImportError, OSError):
            onnx_runtime_available = False

        lm_status = {"enabled": False, "reachable": False}
        if self.sentence_service is not None:
            lm_status = self.sentence_service.get_llm_status()
            if lm_status.get("ok"):
                lm_status = lm_status["data"]

        allowed_camera = {
            "off",
            "idle",
            "initializing",
            "active",
            "permission_denied",
            "unavailable",
            "stopped",
            "unknown",
        }
        if camera_status not in allowed_camera:
            camera_status = "unknown"
        return {
            "ok": True,
            "data": {
                "model": model_status,
                "onnxRuntimeAvailable": onnx_runtime_available,
                "migrationVersion": migration_version,
                "lmStudio": lm_status,
                "camera": camera_status,
            },
        }

    def save_feedback(self, note):
        session = self._current_user()
        if not session:
            return _error("NO_SESSION", "No active session.")
        valid, _ = validate_text(note, 1000, "Feedback")
        if not valid:
            return _error(
                "VALIDATION",
                "Feedback must contain 1 to 1000 characters.",
            )
        feedback_id = platform_repo.save_feedback(
            self.db,
            session["user_id"],
            note.strip(),
        )
        return {"ok": True, "data": {"feedbackId": feedback_id}}
