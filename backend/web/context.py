from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request

from backend.bridge.profile_api import ProfileApi
from backend.bridge.sentence_api import SentenceApi
from backend.dataset.service import DatasetService
from backend.platform.service import PlatformService
from backend.services.model_registry import ModelRegistryService
from backend.web.responses import ApiError
from backend.web.sessions import SessionIdentity, request_session


@dataclass
class WebContext:
    identity: SessionIdentity
    sessions: object
    profile: ProfileApi
    sentence: SentenceApi
    platform: PlatformService
    datasets: DatasetService


def require_user(request: Request):
    manager = request.app.state.session_manager
    identity = manager.resolve(request.cookies.get(manager.cookie_name))
    if not identity:
        raise ApiError(401, "NO_SESSION", "Authentication is required.")
    return identity


AuthenticatedIdentity = Annotated[SessionIdentity, Depends(require_user)]


def require_admin(identity: AuthenticatedIdentity):
    if identity.is_guest or identity.role != "admin":
        raise ApiError(403, "FORBIDDEN", "Administrator access is required.")
    return identity


def optional_identity(request: Request):
    manager = request.app.state.session_manager
    return manager.resolve(request.cookies.get(manager.cookie_name))


def get_context(
    request: Request,
    identity: AuthenticatedIdentity,
):
    database = request.app.state.db
    sessions = request_session(identity)
    sentence = SentenceApi(database, sessions)
    return WebContext(
        identity=identity,
        sessions=sessions,
        profile=ProfileApi(database, sessions),
        sentence=sentence,
        platform=PlatformService(
            database,
            sessions,
            predictor=request.app.state.predictor,
            sentence_service=sentence,
        ),
        datasets=DatasetService(database, sessions),
    )


WebContextDependency = Annotated[WebContext, Depends(get_context)]


def get_model_service(request: Request):
    return ModelRegistryService(request.app.state.db, request.app.state.predictor)


ModelServiceDependency = Annotated[
    ModelRegistryService,
    Depends(get_model_service),
]
