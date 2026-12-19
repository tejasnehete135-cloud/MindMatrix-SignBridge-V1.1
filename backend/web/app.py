import logging
import sqlite3
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.auth.rate_limit import LoginRateLimiter
from backend.config import load_environment
from backend.db.database import Database
from backend.db.repositories.model_registry_repo import get_active_model
from backend.services.predictor import OnnxPredictor
from backend.web.config import WebConfig
from backend.web.responses import ApiError, error_response
from backend.web.routers import (
    auth,
    datasets,
    models,
    platform,
    profile,
    recognition,
    sentence,
    system,
)
from backend.web.security import (
    RequestSizeLimitMiddleware,
    SecurityHeadersMiddleware,
    WindowRateLimiter,
)
from backend.web.sessions import WebSessionManager

load_environment()
logger = logging.getLogger("mindmatrix.web")

FRONTEND_DIRECTORY = Path(__file__).resolve().parents[2] / "frontend"


def create_app(config=None, *, database=None, predictor=None):
    settings = config or WebConfig.from_env()
    database = database or Database(database_url=settings.database_url)
    if predictor is None:
        predictor = OnnxPredictor()
        active_model = get_active_model(database)
        if active_model:
            predictor.reload(Path(active_model["onnx_path"]).parent)

    @asynccontextmanager
    async def lifespan(_app):
        yield
        if database is not None:
            database.close()

    app = FastAPI(
        title="MindMatrix SignBridge API",
        version="1.0",
        docs_url="/api/docs" if settings.is_development else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if settings.is_development else None,
        lifespan=lifespan,
    )
    app.state.config = settings
    app.state.db = database
    app.state.predictor = predictor
    app.state.session_manager = WebSessionManager(database, settings)
    app.state.auth_rate_limiter = WindowRateLimiter()
    app.state.login_limiter = LoginRateLimiter()

    @app.exception_handler(ApiError)
    async def handle_api_error(_request, exc):
        return JSONResponse(status_code=exc.status_code, content=exc.payload)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_request, _exc):
        return error_response(422, "VALIDATION", "Request validation failed.")

    @app.exception_handler(sqlite3.IntegrityError)
    async def handle_integrity_error(_request, _exc):
        return error_response(
            409,
            "CONFLICT",
            "The request conflicts with existing data.",
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(_request, exc):
        code = "NOT_FOUND" if exc.status_code == 404 else "HTTP_ERROR"
        message = "Resource not found." if exc.status_code == 404 else "Request failed."
        return error_response(exc.status_code, code, message)

    @app.middleware("http")
    async def log_request(request: Request, call_next):
        started = time.perf_counter()
        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            logger.info(
                "event=http_request method=%s status=%s duration_ms=%.2f",
                request.method,
                response.status_code,
                (time.perf_counter() - started) * 1000,
            )
        return response

    @app.middleware("http")
    async def static_asset_mime(request: Request, call_next):
        response = await call_next(request)
        path = request.url.path.lower()
        if path.endswith(".wasm"):
            response.headers["content-type"] = "application/wasm"
        elif path.endswith((".onnx", ".task")):
            response.headers["content-type"] = "application/octet-stream"
        return response

    app.add_middleware(
        RequestSizeLimitMiddleware,
        maximum_bytes=settings.max_request_bytes,
    )
    app.add_middleware(SecurityHeadersMiddleware, config=settings)

    api_routers = (
        auth.router,
        profile.router,
        sentence.router,
        recognition.router,
        platform.router,
        datasets.router,
        models.router,
        system.router,
    )
    for api_router in api_routers:
        app.include_router(api_router, prefix="/api")

    @app.get("/", include_in_schema=False)
    def frontend_entry():
        return FileResponse(FRONTEND_DIRECTORY / "login.html")

    app.mount(
        "/",
        StaticFiles(directory=str(FRONTEND_DIRECTORY), html=True),
        name="frontend",
    )
    return app


app = create_app()


def main():
    import sys

    import uvicorn

    reload = "--reload" in sys.argv[1:]
    uvicorn.run(
        "backend.web.app:app" if reload else app,
        host=app.state.config.host,
        port=app.state.config.port,
        reload=reload,
        log_level=app.state.config.log_level.lower(),
    )


if __name__ == "__main__":
    main()
