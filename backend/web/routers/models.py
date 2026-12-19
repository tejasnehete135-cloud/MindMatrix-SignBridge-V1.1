from fastapi import APIRouter, Depends, Response

from backend.web.context import ModelServiceDependency, require_admin, require_user
from backend.web.responses import ApiEnvelope, result_status
from backend.web.schemas import ActiveModelRequest
from backend.web.security import require_csrf

router = APIRouter()
_PATH_FIELDS = {"onnx_path", "checkpoint_path", "model_dir", "output_dir"}


def _redact(result):
    if isinstance(result, dict):
        return {
            key: _redact(value)
            for key, value in result.items()
            if key not in _PATH_FIELDS
        }
    if isinstance(result, list):
        return [_redact(value) for value in result]
    return result


@router.get(
    "/models",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
    dependencies=[Depends(require_user)],
)
def list_models(service: ModelServiceDependency):
    return _redact(service.list_versions())


@router.get(
    "/models/{model_version_id}/metrics",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
    dependencies=[Depends(require_user)],
)
def get_model_metrics(model_version_id: int, service: ModelServiceDependency):
    return _redact(service.get_metrics(model_version_id))


@router.put(
    "/models/active",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
    dependencies=[Depends(require_admin), Depends(require_csrf)],
)
def set_active_model(
    body: ActiveModelRequest,
    response: Response,
    service: ModelServiceDependency,
):
    result = service.set_active(body.model_version_id)
    response.status_code = result_status(result)
    return _redact(result)
