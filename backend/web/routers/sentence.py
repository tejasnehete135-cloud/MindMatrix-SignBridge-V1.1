from fastapi import APIRouter, Depends, Query, Response

from backend.web.context import WebContextDependency
from backend.web.responses import ApiEnvelope, result_status
from backend.web.schemas import (
    BuildSentenceRequest,
    LandmarkRequest,
    PhraseRequest,
    SpelledWordRequest,
)
from backend.web.security import require_csrf

router = APIRouter()


def _apply_result(result, response):
    response.status_code = result_status(result)
    return result


@router.post(
    "/sentence/build",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
    dependencies=[Depends(require_csrf)],
)
def build_sentence(
    body: BuildSentenceRequest,
    response: Response,
    context: WebContextDependency,
):
    options = body.options.model_dump(exclude_unset=True) if body.options else None
    return _apply_result(
        context.sentence.build_sentence(body.words, options),
        response,
    )


@router.get(
    "/sentence/llm-status",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
)
def llm_status(context: WebContextDependency):
    return context.sentence.get_llm_status()


@router.post("/sentence/recognize-letter", response_model=ApiEnvelope, response_model_exclude_none=True, dependencies=[Depends(require_csrf)])
def recognize_letter(body: LandmarkRequest, context: WebContextDependency):
    return context.sentence.recognize_letter(body.landmarks, body.handedness)


@router.post("/sentence/from-spelling", response_model=ApiEnvelope, response_model_exclude_none=True, dependencies=[Depends(require_csrf)])
def sentence_from_spelling(body: SpelledWordRequest, response: Response, context: WebContextDependency):
    return _apply_result(
        context.sentence.generate_sentence_from_spelling(body.word, body.language),
        response,
    )


@router.get("/phrases", response_model=ApiEnvelope, response_model_exclude_none=True)
def get_phrases(
    context: WebContextDependency,
    language: str | None = Query(default=None, max_length=2),
):
    return context.sentence.get_phrases(language)


@router.post(
    "/phrases",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
    dependencies=[Depends(require_csrf)],
)
def add_phrase(
    body: PhraseRequest,
    response: Response,
    context: WebContextDependency,
):
    return _apply_result(
        context.sentence.add_phrase(body.text, body.language),
        response,
    )


@router.delete(
    "/phrases/{phrase_id}",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
    dependencies=[Depends(require_csrf)],
)
def delete_phrase(
    phrase_id: int,
    response: Response,
    context: WebContextDependency,
):
    return _apply_result(context.sentence.delete_phrase(phrase_id), response)
