import logging

from fastapi import APIRouter, Depends, Request

from backend.web.responses import ApiEnvelope, ApiError
from backend.web.schemas import AppInfoResponse, HealthResponse, OpenExternalRequest
from backend.web.security import require_csrf

logger = logging.getLogger("mindmatrix.web")
router = APIRouter()


@router.get("/app-info", response_model=AppInfoResponse)
def get_app_info(request: Request):
    return {
        "name": "MindMatrix",
        "origin": request.app.state.config.public_base_url,
        "platform": "web",
    }


@router.post(
    "/system/open-external-url",
    response_model=ApiEnvelope,
    dependencies=[Depends(require_csrf)],
    responses={501: {"model": ApiEnvelope}},
)
def open_external_url(body: OpenExternalRequest):
    raise ApiError(
        501,
        "NOT_IMPLEMENTED",
        "Opening external URLs is a desktop-only operation.",
    )


@router.get("/health", response_model=HealthResponse)
def health(request: Request):
    try:
        with request.app.state.db.connect() as connection:
            row = connection.execute(
                "SELECT MAX(version) FROM schema_version"
            ).fetchone()
            migration_version = int(row[0] or 0)
    except Exception as exc:
        logger.error(
            "event=health_database_unavailable exception_type=%s",
            type(exc).__name__,
        )
        raise ApiError(503, "DATABASE_UNAVAILABLE", "Database is unavailable.") from exc
    return {
        "ok": True,
        "data": {
            "status": "ok",
            "database": "ok",
            "migrationVersion": migration_version,
        },
    }
