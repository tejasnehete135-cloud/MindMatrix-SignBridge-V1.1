from fastapi import APIRouter, Depends, Response

from backend.web.context import WebContextDependency
from backend.web.responses import ApiEnvelope, result_status
from backend.web.schemas import SaveProfileRequest, SettingsRequest
from backend.web.security import require_csrf

router = APIRouter()


def _apply_result(result, response):
    response.status_code = result_status(result)
    return result


@router.get("/profile", response_model=ApiEnvelope, response_model_exclude_none=True)
def get_profile(context: WebContextDependency):
    return context.profile.get_profile()


@router.put(
    "/profile",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
    dependencies=[Depends(require_csrf)],
)
def save_profile(
    body: SaveProfileRequest,
    response: Response,
    context: WebContextDependency,
):
    return _apply_result(
        context.profile.save_profile(body.model_dump(exclude_unset=True)),
        response,
    )


@router.get("/settings", response_model=ApiEnvelope, response_model_exclude_none=True)
def get_settings(context: WebContextDependency):
    return context.profile.get_settings()


@router.put(
    "/settings",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
    dependencies=[Depends(require_csrf)],
)
def save_settings(
    body: SettingsRequest,
    response: Response,
    context: WebContextDependency,
):
    return _apply_result(context.profile.save_settings(body.values), response)
