from fastapi import APIRouter, Depends, Query, Response

from backend.web.context import WebContextDependency, require_admin
from backend.web.responses import ApiEnvelope, result_status
from backend.web.schemas import (
    CategoryCreateRequest,
    CategoryUpdateRequest,
    CollectionStartRequest,
    DatasetCreateRequest,
    DatasetExportRequest,
    DatasetSampleRequest,
    DatasetUpdateRequest,
    SampleReviewRequest,
)
from backend.web.security import require_csrf

router = APIRouter(dependencies=[Depends(require_admin)])
_PATH_FIELDS = {
    "onnx_path",
    "checkpoint_path",
    "outputDir",
    "output_dir",
    "model_dir",
    "export_path",
}


def _redact_paths(value):
    if isinstance(value, dict):
        return {
            key: _redact_paths(item)
            for key, item in value.items()
            if key not in _PATH_FIELDS
        }
    if isinstance(value, list):
        return [_redact_paths(item) for item in value]
    return value


def _apply_result(result, response):
    response.status_code = result_status(result)
    return _redact_paths(result)


@router.get("/datasets", response_model=ApiEnvelope, response_model_exclude_none=True)
def list_datasets(context: WebContextDependency):
    return _redact_paths(context.datasets.list_datasets())


@router.post(
    "/datasets",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
    dependencies=[Depends(require_csrf)],
)
def create_dataset(
    body: DatasetCreateRequest,
    response: Response,
    context: WebContextDependency,
):
    return _apply_result(
        context.datasets.create_dataset(body.identifier, body.name, body.description),
        response,
    )


@router.patch(
    "/datasets/{dataset_id}",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
    dependencies=[Depends(require_csrf)],
)
def update_dataset(
    dataset_id: int,
    body: DatasetUpdateRequest,
    response: Response,
    context: WebContextDependency,
):
    return _apply_result(
        context.datasets.update_dataset(
            dataset_id,
            **body.model_dump(exclude_unset=True),
        ),
        response,
    )


@router.get(
    "/datasets/{dataset_id}",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
)
def get_dataset(dataset_id: int, context: WebContextDependency):
    return _redact_paths(context.datasets.get_dataset(dataset_id))


@router.get(
    "/datasets/{dataset_id}/categories",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
)
def list_categories(dataset_id: int, context: WebContextDependency):
    return _redact_paths(context.datasets.list_categories(dataset_id))


@router.post(
    "/datasets/{dataset_id}/categories",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
    dependencies=[Depends(require_csrf)],
)
def create_category(
    dataset_id: int,
    body: CategoryCreateRequest,
    response: Response,
    context: WebContextDependency,
):
    return _apply_result(
        context.datasets.create_category(
            dataset_id,
            body.identifier,
            body.label,
            body.description,
        ),
        response,
    )


@router.patch(
    "/dataset-categories/{category_id}",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
    dependencies=[Depends(require_csrf)],
)
def update_category(
    category_id: int,
    body: CategoryUpdateRequest,
    response: Response,
    context: WebContextDependency,
):
    return _apply_result(
        context.datasets.update_category(
            category_id,
            **body.model_dump(exclude_unset=True),
        ),
        response,
    )


@router.delete(
    "/dataset-categories/{category_id}",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
    dependencies=[Depends(require_csrf)],
)
def delete_category(
    category_id: int,
    response: Response,
    context: WebContextDependency,
):
    return _apply_result(context.datasets.delete_category(category_id), response)


@router.post(
    "/datasets/{dataset_id}/collections",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
    dependencies=[Depends(require_csrf)],
)
def start_collection(
    dataset_id: int,
    body: CollectionStartRequest,
    response: Response,
    context: WebContextDependency,
):
    return _apply_result(
        context.datasets.start_collection(dataset_id, body.category_id),
        response,
    )


@router.post(
    "/datasets/{dataset_id}/collections/{session_uuid}/stop",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
    dependencies=[Depends(require_csrf)],
)
def stop_collection(
    dataset_id: int,
    session_uuid: str,
    response: Response,
    context: WebContextDependency,
):
    return _apply_result(
        context.datasets.stop_collection(dataset_id, session_uuid),
        response,
    )


@router.post(
    "/datasets/{dataset_id}/collections/{session_uuid}/samples",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
    dependencies=[Depends(require_csrf)],
)
def save_sample(
    dataset_id: int,
    session_uuid: str,
    body: DatasetSampleRequest,
    response: Response,
    context: WebContextDependency,
):
    features = body.features
    if any(
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not -5 <= value <= 5
        for value in features
    ):
        return _apply_result(
            {
                "ok": False,
                "error": {
                    "code": "VALIDATION",
                    "message": "Landmarks must contain 63 finite values from -5 to 5.",
                },
            },
            response,
        )
    return _apply_result(
        context.datasets.save_sample(
            dataset_id,
            session_uuid,
            body.category_id,
            body.handedness,
            features,
        ),
        response,
    )


@router.get(
    "/datasets/{dataset_id}/samples",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
)
def list_samples(
    dataset_id: int,
    context: WebContextDependency,
    status: str | None = Query(default=None, max_length=16),
    limit: int = Query(default=200, ge=1, le=500),
):
    return _redact_paths(context.datasets.list_samples(dataset_id, status, limit))


@router.patch(
    "/dataset-samples/{sample_id}/review",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
    dependencies=[Depends(require_csrf)],
)
def review_sample(
    sample_id: int,
    body: SampleReviewRequest,
    response: Response,
    context: WebContextDependency,
):
    return _apply_result(
        context.datasets.review_sample(
            sample_id,
            body.action,
            body.category_id,
            body.note,
        ),
        response,
    )


@router.get(
    "/datasets/{dataset_id}/quality",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
)
def get_quality(dataset_id: int, context: WebContextDependency):
    return _redact_paths(context.datasets.get_quality(dataset_id))


@router.post(
    "/datasets/{dataset_id}/exports",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
    dependencies=[Depends(require_csrf)],
)
def export_dataset(
    dataset_id: int,
    body: DatasetExportRequest,
    response: Response,
    context: WebContextDependency,
):
    return _apply_result(
        context.datasets.export_dataset(
            dataset_id,
            body.train_ratio,
            body.validation_ratio,
            body.test_ratio,
            body.seed,
        ),
        response,
    )


@router.get(
    "/datasets/{dataset_id}/exports",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
)
def list_exports(dataset_id: int, context: WebContextDependency):
    return _redact_paths(context.datasets.list_exports(dataset_id))
