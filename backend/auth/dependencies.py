"""FastAPI dependencies for authentication, authorization, CSRF protection, and readiness."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit

from fastapi import Depends, HTTPException, Request, status

from backend.db.client import get_db

from .config import (
    ACCESS_COOKIE_NAME,
    AuthConfig,
    AuthConfigError,
    CSRF_COOKIE_NAME,
    CSRF_HEADER_NAME,
    get_auth_config,
)
from .repository import AuthRepository
from .security import InvalidTokenError, constant_time_equals, decode_access_token
from .service import AuthService


def get_config_dependency() -> AuthConfig:
    try:
        return get_auth_config()
    except AuthConfigError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Authentication is not configured: {exc}",
        ) from exc


def get_repository_dependency() -> AuthRepository:
    try:
        db = get_db()
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is not connected. Configure MONGODB_URI to enable authentication.",
        ) from exc
    return AuthRepository(db)


def get_auth_service(
    config: AuthConfig = Depends(get_config_dependency),
    repo: AuthRepository = Depends(get_repository_dependency),
) -> AuthService:
    return AuthService(config=config, repo=repo)


def _extract_origin_from_referer(referer: str) -> str:
    parsed = urlsplit(referer)
    if not parsed.scheme or not parsed.netloc:
        return ""
    return f"{parsed.scheme}://{parsed.netloc}".rstrip("/")


def verify_csrf_and_origin(
    request: Request,
    config: AuthConfig = Depends(get_config_dependency),
) -> None:
    """
    Protect cookie-authenticated state-changing endpoints against CSRF.
    1. Validate Origin (or Referer) matches configured allowed origins when present.
    2. Require matching double-submit CSRF cookie + X-CSRF-Token header when auth cookies exist.
    """
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return

    origin = (request.headers.get("origin") or "").strip().rstrip("/")
    referer = (request.headers.get("referer") or "").strip()
    allowed = set(config.cors_origins)

    if origin and origin not in allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Origin not allowed for state-changing request.",
        )
    if not origin and referer:
        ref_origin = _extract_origin_from_referer(referer)
        if ref_origin and ref_origin not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Referer origin not allowed for state-changing request.",
            )

    # Pure Authorization-header clients (no auth cookies) are not susceptible to cookie CSRF.
    has_auth_cookie = bool(
        request.cookies.get(ACCESS_COOKIE_NAME)
        or request.cookies.get("ls_refresh")
    )
    if not has_auth_cookie:
        return

    csrf_cookie = request.cookies.get(CSRF_COOKIE_NAME, "")
    csrf_header = request.headers.get(CSRF_HEADER_NAME, "")
    if not csrf_cookie or not csrf_header or not constant_time_equals(csrf_cookie, csrf_header):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid or missing CSRF token.",
        )


def _extract_access_token(request: Request) -> str | None:
    cookie_token = request.cookies.get(ACCESS_COOKIE_NAME)
    if cookie_token:
        return cookie_token
    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    return None


async def get_current_user(
    request: Request,
    config: AuthConfig = Depends(get_config_dependency),
    repo: AuthRepository = Depends(get_repository_dependency),
) -> dict[str, Any]:
    """Authenticate the current user from HttpOnly cookie (or Bearer header) and verify live DB state."""
    raw_token = _extract_access_token(request)
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    try:
        payload = decode_access_token(raw_token, config)
    except InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc

    user_doc = await repo.find_user_by_id(payload["sub"])
    if user_doc is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account no longer exists.",
        )
    if not user_doc.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been disabled.",
        )
    if not user_doc.get("email_verified", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email verification is required.",
        )
    return user_doc


async def require_admin(
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Restrict access to verified, active users with role='admin'."""
    if current_user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator privileges required.",
        )
    return current_user
