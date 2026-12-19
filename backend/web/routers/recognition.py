from fastapi import APIRouter, Depends

from backend.services.predictor import PredictionUnavailable
from backend.web.context import WebContextDependency
from backend.web.responses import ApiEnvelope, ApiError
from backend.web.schemas import LandmarkRequest
from backend.web.security import require_csrf

router = APIRouter()


@router.post(
    "/recognition/classify",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
    dependencies=[Depends(require_csrf)],
)
def classify_landmarks(
    body: LandmarkRequest,
    context: WebContextDependency,
):
    predictor = context.platform.predictor
    status = predictor.status()
    if not status["loaded"]:
        return {
            "ok": True,
            "data": {
                "ready": False,
                "reason": status.get("reason") or "model_not_found",
            },
        }
    try:
        prediction = predictor.predict(body.landmarks, body.handedness)
    except (ValueError, TypeError) as exc:
        raise ApiError(422, "VALIDATION", "Invalid hand landmarks.") from exc
    except PredictionUnavailable as exc:
        raise ApiError(
            503, "PREDICTION_UNAVAILABLE", "Recognition is unavailable."
        ) from exc
    return {"ok": True, "data": {"ready": True, **prediction}}


@router.get(
    "/recognition/model-status",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
)
def get_model_status(context: WebContextDependency):
    return {"ok": True, "data": context.platform.predictor.status()}


@router.post(
    "/recognition/reset",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
    dependencies=[Depends(require_csrf)],
)
def reset_recognition(context: WebContextDependency):
    return {"ok": True, "data": {"reset": True}}
