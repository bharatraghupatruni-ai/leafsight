"""FastAPI routers for /api/auth/* and /api/admin/* endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from backend.db.client import check_db_health

from .config import (
    AuthConfig,
    CSRF_COOKIE_NAME,
    REFRESH_COOKIE_NAME,
    get_auth_runtime_flags,
)
from .dependencies import (
    get_auth_service,
    get_config_dependency,
    get_current_user,
    require_admin,
    verify_csrf_and_origin,
)
from .rate_limit import (
    LIMIT_CHANGE_PASSWORD,
    LIMIT_FORGOT_PASSWORD,
    LIMIT_LOGIN_EMAIL,
    LIMIT_LOGIN_IP,
    LIMIT_REFRESH,
    LIMIT_REGISTER,
    LIMIT_RESEND_VERIFY,
    LIMIT_RESET_PASSWORD,
    LIMIT_VERIFY_EMAIL,
    rate_limiter,
)
from .repository import serialize_public_user
from .schemas import (
    AdminActivityItem,
    AdminUpdateUserRoleRequest,
    AdminUpdateUserStatusRequest,
    AuthMessageResponse,
    AuthSessionResponse,
    AuthStatusResponse,
    ChangePasswordRequest,
    EmailOnlyRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenRequest,
    UpdateProfileRequest,
    UserPublic,
)
from .security import clear_auth_cookies, issue_csrf_cookie, set_auth_cookies
from .service import AuthService

auth_router = APIRouter(prefix="/api/auth", tags=["Authentication"])
admin_router = APIRouter(prefix="/api/admin", tags=["Administration"])


def _client_ip(request: Request) -> str:
    return request.client.host if request.client and request.client.host else "unknown"


@auth_router.get("/status", response_model=AuthStatusResponse)
async def auth_status() -> AuthStatusResponse:
    flags = get_auth_runtime_flags()
    db_health = await check_db_health()
    return AuthStatusResponse(
        auth_configured=flags["auth_configured"],
        db_connected=bool(db_health.get("connected") is True and db_health.get("status") == "ok"),
        email_configured=flags["email_configured"],
        dev_token_echo=flags["dev_token_echo"],
    )


@auth_router.get("/csrf")
async def get_csrf_token(
    request: Request,
    response: Response,
    config: AuthConfig = Depends(get_config_dependency),
) -> dict[str, str]:
    existing = request.cookies.get(CSRF_COOKIE_NAME)
    token = issue_csrf_cookie(response, config, token=existing or None)
    return {"csrf_token": token}


@auth_router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    response_model=AuthMessageResponse,
    dependencies=[Depends(verify_csrf_and_origin)],
)
async def register(
    payload: RegisterRequest,
    request: Request,
    service: AuthService = Depends(get_auth_service),
) -> AuthMessageResponse:
    ip = _client_ip(request)
    rate_limiter.enforce(f"register:ip:{ip}", LIMIT_REGISTER)
    result = await service.register_user(
        full_name=payload.full_name,
        email=payload.email,
        password=payload.password,
        confirm_password=payload.confirm_password,
        terms_accepted=payload.terms_accepted,
    )
    return AuthMessageResponse(**result)


@auth_router.post(
    "/verify-email",
    response_model=AuthMessageResponse,
    dependencies=[Depends(verify_csrf_and_origin)],
)
async def verify_email(
    payload: TokenRequest,
    request: Request,
    service: AuthService = Depends(get_auth_service),
) -> AuthMessageResponse:
    ip = _client_ip(request)
    rate_limiter.enforce(f"verify:ip:{ip}", LIMIT_VERIFY_EMAIL)
    result = await service.verify_email(raw_token=payload.token)
    return AuthMessageResponse(**result)


@auth_router.post(
    "/resend-verification",
    response_model=AuthMessageResponse,
    dependencies=[Depends(verify_csrf_and_origin)],
)
async def resend_verification(
    payload: EmailOnlyRequest,
    request: Request,
    service: AuthService = Depends(get_auth_service),
) -> AuthMessageResponse:
    ip = _client_ip(request)
    rate_limiter.enforce(f"resend:ip:{ip}", LIMIT_RESEND_VERIFY)
    rate_limiter.enforce(f"resend:email:{payload.email.strip().lower()}", LIMIT_RESEND_VERIFY)
    result = await service.resend_verification(email=payload.email)
    return AuthMessageResponse(**result)


@auth_router.post(
    "/login",
    response_model=AuthSessionResponse,
    dependencies=[Depends(verify_csrf_and_origin)],
)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    service: AuthService = Depends(get_auth_service),
) -> AuthSessionResponse:
    ip = _client_ip(request)
    email_key = payload.email.strip().lower()
    rate_limiter.enforce(f"login:ip:{ip}", LIMIT_LOGIN_IP)
    rate_limiter.enforce(f"login:email:{email_key}", LIMIT_LOGIN_EMAIL)

    bundle = await service.login_user(
        email=payload.email,
        password=payload.password,
        user_agent=request.headers.get("user-agent"),
        ip_address=ip,
    )
    set_auth_cookies(
        response,
        access_token=bundle.access_token,
        access_expires_in=bundle.access_expires_in,
        refresh_token=bundle.refresh_token,
        config=service.config,
    )
    return AuthSessionResponse(user=UserPublic(**bundle.user), expires_in=bundle.access_expires_in)


@auth_router.post(
    "/refresh",
    response_model=AuthSessionResponse,
    dependencies=[Depends(verify_csrf_and_origin)],
)
async def refresh(
    request: Request,
    response: Response,
    service: AuthService = Depends(get_auth_service),
) -> AuthSessionResponse:
    ip = _client_ip(request)
    rate_limiter.enforce(f"refresh:ip:{ip}", LIMIT_REFRESH)

    raw_refresh = request.cookies.get(REFRESH_COOKIE_NAME)
    try:
        bundle = await service.refresh_session(
            raw_refresh_token=raw_refresh,
            user_agent=request.headers.get("user-agent"),
            ip_address=ip,
        )
    except HTTPException:
        clear_auth_cookies(response, service.config)
        raise

    set_auth_cookies(
        response,
        access_token=bundle.access_token,
        access_expires_in=bundle.access_expires_in,
        refresh_token=bundle.refresh_token,
        config=service.config,
    )
    return AuthSessionResponse(
        user=UserPublic(**bundle.user),
        expires_in=bundle.access_expires_in,
        message="Session refreshed.",
    )


@auth_router.post(
    "/logout",
    response_model=AuthMessageResponse,
    dependencies=[Depends(verify_csrf_and_origin)],
)
async def logout(
    request: Request,
    response: Response,
    config: AuthConfig = Depends(get_config_dependency),
) -> AuthMessageResponse:
    raw_refresh = request.cookies.get(REFRESH_COOKIE_NAME)
    if raw_refresh:
        try:
            from .dependencies import get_repository_dependency
            repo = get_repository_dependency()
            service = AuthService(config=config, repo=repo)
            await service.logout_user(raw_refresh_token=raw_refresh)
        except Exception:
            # Always clear cookies even if DB is temporarily unavailable.
            pass
    clear_auth_cookies(response, config)
    return AuthMessageResponse(message="Signed out successfully.")


@auth_router.post(
    "/forgot-password",
    response_model=AuthMessageResponse,
    dependencies=[Depends(verify_csrf_and_origin)],
)
async def forgot_password(
    payload: EmailOnlyRequest,
    request: Request,
    service: AuthService = Depends(get_auth_service),
) -> AuthMessageResponse:
    ip = _client_ip(request)
    rate_limiter.enforce(f"forgot:ip:{ip}", LIMIT_FORGOT_PASSWORD)
    rate_limiter.enforce(f"forgot:email:{payload.email.strip().lower()}", LIMIT_FORGOT_PASSWORD)
    result = await service.forgot_password(email=payload.email)
    return AuthMessageResponse(**result)


@auth_router.post(
    "/reset-password",
    response_model=AuthMessageResponse,
    dependencies=[Depends(verify_csrf_and_origin)],
)
async def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    service: AuthService = Depends(get_auth_service),
) -> AuthMessageResponse:
    ip = _client_ip(request)
    rate_limiter.enforce(f"reset:ip:{ip}", LIMIT_RESET_PASSWORD)
    result = await service.reset_password(
        raw_token=payload.token,
        new_password=payload.new_password,
        confirm_password=payload.confirm_password,
    )
    return AuthMessageResponse(**result)


@auth_router.get("/me", response_model=UserPublic)
async def get_me(current_user: dict[str, Any] = Depends(get_current_user)) -> UserPublic:
    return UserPublic(**serialize_public_user(current_user))


@auth_router.patch(
    "/me",
    response_model=UserPublic,
    dependencies=[Depends(verify_csrf_and_origin)],
)
async def update_me(
    payload: UpdateProfileRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    service: AuthService = Depends(get_auth_service),
) -> UserPublic:
    updated = await service.update_profile(
        user_id=str(current_user["_id"]),
        full_name=payload.full_name,
        avatar_url=payload.avatar_url,
        store_images=payload.store_images,
    )
    return UserPublic(**updated)


@auth_router.post(
    "/change-password",
    response_model=AuthMessageResponse,
    dependencies=[Depends(verify_csrf_and_origin)],
)
async def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    response: Response,
    current_user: dict[str, Any] = Depends(get_current_user),
    service: AuthService = Depends(get_auth_service),
) -> AuthMessageResponse:
    rate_limiter.enforce(f"changepw:user:{current_user['_id']}", LIMIT_CHANGE_PASSWORD)
    result = await service.change_password(
        user_doc=current_user,
        current_password=payload.current_password,
        new_password=payload.new_password,
        confirm_password=payload.confirm_password,
    )
    clear_auth_cookies(response, service.config)
    return AuthMessageResponse(**result)


# ---------------------------------------------------------------------------
# Administrator routes (strictly require role='admin')
# ---------------------------------------------------------------------------

@admin_router.get("/users", response_model=list[UserPublic])
async def admin_list_users(
    limit: int = 100,
    _: dict[str, Any] = Depends(require_admin),
    service: AuthService = Depends(get_auth_service),
) -> list[UserPublic]:
    users = await service.admin_list_users(limit=limit)
    return [UserPublic(**u) for u in users]


@admin_router.patch(
    "/users/{user_id}/status",
    response_model=UserPublic,
    dependencies=[Depends(verify_csrf_and_origin)],
)
async def admin_update_user_status(
    user_id: str,
    payload: AdminUpdateUserStatusRequest,
    admin_user: dict[str, Any] = Depends(require_admin),
    service: AuthService = Depends(get_auth_service),
) -> UserPublic:
    updated = await service.admin_set_user_status(
        admin_user=admin_user,
        target_user_id=user_id,
        is_active=payload.is_active,
    )
    return UserPublic(**updated)


@admin_router.patch(
    "/users/{user_id}/role",
    response_model=UserPublic,
    dependencies=[Depends(verify_csrf_and_origin)],
)
async def admin_update_user_role(
    user_id: str,
    payload: AdminUpdateUserRoleRequest,
    admin_user: dict[str, Any] = Depends(require_admin),
    service: AuthService = Depends(get_auth_service),
) -> UserPublic:
    updated = await service.admin_set_user_role(
        admin_user=admin_user,
        target_user_id=user_id,
        role=payload.role,
    )
    return UserPublic(**updated)


@admin_router.get("/activity", response_model=list[AdminActivityItem])
async def admin_list_activity(
    limit: int = 100,
    _: dict[str, Any] = Depends(require_admin),
    service: AuthService = Depends(get_auth_service),
) -> list[AdminActivityItem]:
    items = await service.admin_list_activity(limit=limit)
    return [AdminActivityItem(**item) for item in items]
