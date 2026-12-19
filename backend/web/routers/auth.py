import secrets

from fastapi import APIRouter, Depends, Request, Response

from backend.auth.session_store import SessionStore
from backend.bridge.auth_api import AuthApi
from backend.db.repositories.users_repo import create_guest
from backend.web.context import AuthenticatedIdentity
from backend.web.responses import ApiEnvelope, result_status
from backend.web.schemas import DeleteDataRequest, LoginRequest, RegisterRequest
from backend.web.security import enforce_rate_limit, require_csrf

router = APIRouter()


def _auth_api(request):
    return AuthApi(
        request.app.state.db,
        SessionStore(),
        rate_limiter=request.app.state.login_limiter,
    )


def _apply_result(result, response):
    response.status_code = result_status(result)
    return result


@router.get("/csrf", response_model=ApiEnvelope, response_model_exclude_none=True)
def csrf_token(request: Request, response: Response):
    token = secrets.token_urlsafe(32)
    request.app.state.session_manager.set_csrf_cookie(response, token)
    return {"ok": True, "data": {"token": token, "header": "X-CSRF-Token"}}


@router.post(
    "/auth/register",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
    dependencies=[Depends(require_csrf)],
)
def register(body: RegisterRequest, request: Request, response: Response):
    enforce_rate_limit(
        request,
        "registration",
        limit=5,
        window_seconds=3600,
    )
    service = _auth_api(request)
    result = service.register_user(body.name, body.email, body.password)
    if not result["ok"] and result.get("error", {}).get("code") in {
        "EMAIL_EXISTS",
        "REGISTRATION_FAILED",
    }:
        result = {
            "ok": False,
            "error": {
                "code": "REGISTRATION_FAILED",
                "message": "Could not create an account with the provided details.",
            },
        }
    if result["ok"]:
        data = result["data"]
        request.app.state.session_manager.issue(
            response,
            data["userId"],
            False,
            data["role"],
            previous_token=request.cookies.get(
                request.app.state.session_manager.cookie_name
            ),
        )
    return _apply_result(result, response)


@router.post(
    "/auth/login",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
    dependencies=[Depends(require_csrf)],
)
def login(body: LoginRequest, request: Request, response: Response):
    enforce_rate_limit(
        request,
        "login",
        limit=30,
        window_seconds=900,
        identity=body.email.strip().lower(),
    )
    result = _auth_api(request).login_user(body.email, body.password)
    if result["ok"]:
        data = result["data"]
        request.app.state.session_manager.issue(
            response,
            data["userId"],
            False,
            data["role"],
            previous_token=request.cookies.get(
                request.app.state.session_manager.cookie_name
            ),
        )
    return _apply_result(result, response)


@router.post(
    "/auth/guest",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
    dependencies=[Depends(require_csrf)],
)
def guest(request: Request, response: Response):
    user_id = create_guest(request.app.state.db)
    session = SessionStore().create(user_id, True, "user")
    request.app.state.session_manager.issue(
        response,
        user_id,
        True,
        "user",
        previous_token=request.cookies.get(
            request.app.state.session_manager.cookie_name
        ),
    )
    return {
        "ok": True,
        "data": {
            "userId": user_id,
            "role": "user",
            "isGuest": True,
            "session": session,
        },
    }


@router.post(
    "/auth/logout",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
    dependencies=[Depends(require_csrf)],
)
def logout(request: Request, response: Response):
    token = request.cookies.get(request.app.state.session_manager.cookie_name)
    if token:
        request.app.state.session_manager.revoke(token)
    request.app.state.session_manager.clear_cookies(response)
    return {"ok": True, "data": {"loggedOut": True}}


@router.delete(
    "/profile/data",
    response_model=ApiEnvelope,
    response_model_exclude_none=True,
    dependencies=[Depends(require_csrf)],
)
def delete_my_data(
    body: DeleteDataRequest,
    request: Request,
    response: Response,
    identity: AuthenticatedIdentity,
):
    sessions = SessionStore()
    sessions.create(identity.user_id, identity.is_guest, identity.role)
    result = AuthApi(
        request.app.state.db,
        sessions,
        rate_limiter=request.app.state.login_limiter,
    ).delete_my_data(body.confirm, body.password)
    if result["ok"]:
        request.app.state.session_manager.revoke(identity.token)
        request.app.state.session_manager.clear_cookies(response)
    return _apply_result(result, response)
