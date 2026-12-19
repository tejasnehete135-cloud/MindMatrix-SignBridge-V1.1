from fastapi import APIRouter, Depends, Query, Response

from backend.web.context import WebContextDependency
from backend.web.responses import ApiEnvelope, result_status
from backend.web.schemas import (
    FeedbackRequest,
    HistoryRequest,
    PracticeAttemptRequest,
    PreferencesRequest,
)
from backend.web.security import require_csrf

router = APIRouter()


def _apply_result(result, response):
    response.status_code = result_status(result)
    return result


@router.get(
    "/preferences",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
)
def get_preferences(context: WebContextDependency):
    return context.platform.get_preferences()


@router.put(
    "/preferences",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
    dependencies=[Depends(require_csrf)],
)
def save_preferences(
    body: PreferencesRequest,
    response: Response,
    context: WebContextDependency,
):
    return _apply_result(
        context.platform.save_preferences(body.values),
        response,
    )


@router.post(
    "/history",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
    dependencies=[Depends(require_csrf)],
)
def save_history(
    body: HistoryRequest,
    response: Response,
    context: WebContextDependency,
):
    return _apply_result(
        context.platform.save_history_session(
            body.recognized_signs,
            body.compiled_sentence,
            body.started_at,
            body.ended_at,
        ),
        response,
    )


@router.get("/history", response_model=ApiEnvelope, response_model_exclude_none=True)
def list_history(
    context: WebContextDependency,
    limit: int = Query(default=100, ge=1, le=500),
):
    return context.platform.list_history(limit)


@router.delete(
    "/history/{session_id}",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
    dependencies=[Depends(require_csrf)],
)
def delete_history(
    session_id: int,
    response: Response,
    context: WebContextDependency,
):
    return _apply_result(context.platform.delete_history(session_id), response)


@router.get(
    "/history/export",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
)
def export_history(
    response: Response,
    context: WebContextDependency,
    format_name: str = Query(default="json", alias="format", max_length=4),
):
    result = context.platform.export_history(format_name)
    response.status_code = result_status(result)
    return result


@router.get(
    "/practice",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
)
def list_practice_prompts(context: WebContextDependency):
    return context.platform.list_practice_prompts()


@router.post(
    "/practice/attempts",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
    dependencies=[Depends(require_csrf)],
)
def save_practice_attempt(
    body: PracticeAttemptRequest,
    response: Response,
    context: WebContextDependency,
):
    return _apply_result(
        context.platform.save_practice_attempt(
            body.prompt_label,
            body.recognized_label,
            body.confidence,
        ),
        response,
    )


@router.get(
    "/diagnostics",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
)
def get_diagnostics(
    context: WebContextDependency,
    camera_status: str = Query(default="unknown", max_length=32),
):
    return context.platform.get_diagnostics(camera_status="unknown")


@router.post(
    "/feedback",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
    dependencies=[Depends(require_csrf)],
)
def save_feedback(
    body: FeedbackRequest,
    response: Response,
    context: WebContextDependency,
):
    return _apply_result(context.platform.save_feedback(body.note), response)
