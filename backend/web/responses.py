from fastapi.responses import JSONResponse
from pydantic import BaseModel


class ApiEnvelope(BaseModel):
    ok: bool
    data: dict | None = None
    error: dict | None = None


ERROR_STATUS = {
    "VALIDATION": 422,
    "INVALID_CREDENTIALS": 401,
    "NO_SESSION": 401,
    "FORBIDDEN": 403,
    "NOT_FOUND": 404,
    "EMAIL_EXISTS": 409,
    "REGISTRATION_FAILED": 400,
    "CONFIRMATION_REQUIRED": 400,
    "PHRASE_LIMIT": 409,
    "TOO_MANY_ATTEMPTS": 429,
    "RATE_LIMITED": 429,
    "MODEL_UNAVAILABLE": 503,
    "LLM_UNAVAILABLE": 503,
    "TTS_UNAVAILABLE": 503,
    "STORAGE_ERROR": 503,
}


class ApiError(Exception):
    def __init__(self, status_code, code, message):
        self.status_code = status_code
        self.payload = {
            "ok": False,
            "error": {"code": code, "message": message},
        }
        super().__init__(message)


def result_status(result):
    if result.get("ok"):
        return 200
    error = result.get("error") or {}
    return ERROR_STATUS.get(error.get("code"), 400)


def json_result(result, *, status_code=None):
    return JSONResponse(
        status_code=status_code or result_status(result),
        content=result,
    )


def error_response(status_code, code, message):
    return JSONResponse(
        status_code=status_code,
        content={"ok": False, "error": {"code": code, "message": message}},
    )
