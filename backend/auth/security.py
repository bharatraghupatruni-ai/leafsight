"""Password hashing (Argon2id), token generation/hashing, JWT access tokens, and cookie helpers."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import Response

from .config import (
    ACCESS_COOKIE_NAME,
    AuthConfig,
    CSRF_COOKIE_NAME,
    REFRESH_COOKIE_NAME,
)

# Argon2id tuned for responsive interactive auth with strong memory-hard resistance.
_PASSWORD_HASHER = PasswordHasher(
    time_cost=2,
    memory_cost=65536,  # 64 MiB
    parallelism=2,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)

# Precomputed dummy hash so unknown-email login runs Argon2id work (reduces timing side channel).
_DUMMY_PASSWORD_HASH = _PASSWORD_HASHER.hash("LeafSight-Timing-Defense-Dummy-0!")

_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")
_LETTER_PATTERN = re.compile(r"[A-Za-z]")
_DIGIT_PATTERN = re.compile(r"\d")


class InvalidTokenError(ValueError):
    """Raised when an access token is missing, malformed, expired, or has wrong claims."""


def validate_email_address(email: str) -> str:
    """Validate and normalize an email address consistently."""
    if not isinstance(email, str):
        raise ValueError("Enter a valid email address.")
    normalized = email.strip().lower()
    if len(normalized) > 254 or not _EMAIL_PATTERN.match(normalized):
        raise ValueError("Enter a valid email address.")
    return normalized


def validate_password_policy(password: str, *, email: str | None = None) -> None:
    """Enforce a balanced, user-friendly password policy."""
    if not isinstance(password, str) or len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if len(password) > 128:
        raise ValueError("Password must not exceed 128 characters.")
    if not password.strip():
        raise ValueError("Password cannot be blank.")
    if not _LETTER_PATTERN.search(password) or not _DIGIT_PATTERN.search(password):
        raise ValueError("Password must include at least one letter and one number.")
    if email:
        local_part = email.strip().lower().split("@", 1)[0]
        if len(local_part) >= 4 and password.strip().lower() == local_part:
            raise ValueError("Password must not match your email address.")


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _PASSWORD_HASHER.hash(password)


def verify_password(password_hash: str | None, password: str) -> tuple[bool, bool]:
    """
    Verify a password against an Argon2id hash.
    Returns (is_valid, needs_rehash). Always executes hash work even when hash is absent.
    """
    target_hash = password_hash if password_hash else _DUMMY_PASSWORD_HASH
    try:
        valid = _PASSWORD_HASHER.verify(target_hash, password)
        if not password_hash:
            return False, False
        return valid, _PASSWORD_HASHER.check_needs_rehash(password_hash)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False, False


def generate_opaque_token(nbytes: int = 32) -> str:
    """Generate a cryptographically secure URL-safe random token."""
    return secrets.token_urlsafe(nbytes)


def hash_opaque_token(raw_token: str) -> str:
    """Return the SHA-256 hex digest of an opaque token for storage/lookup."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def constant_time_equals(a: str, b: str) -> bool:
    """Constant-time string comparison."""
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def create_access_token(
    *,
    user_id: str,
    role: str,
    config: AuthConfig,
    now: datetime | None = None,
) -> tuple[str, int]:
    """
    Create a short-lived signed JWT access token.
    Returns (token_str, expires_in_seconds).
    """
    issued_at = now or datetime.now(timezone.utc)
    expires_in = config.access_token_expire_minutes * 60
    expires_at = issued_at + timedelta(seconds=expires_in)

    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role,
        "typ": "access",
        "iss": config.jwt_issuer,
        "aud": config.jwt_audience,
        "iat": int(issued_at.timestamp()),
        "exp": int(expires_at.timestamp()),
        "jti": uuid.uuid4().hex,
    }
    token = jwt.encode(payload, config.jwt_secret_key, algorithm="HS256")
    return token, expires_in


def decode_access_token(token: str, config: AuthConfig) -> dict[str, Any]:
    """Decode and strictly verify a JWT access token."""
    if not token or not isinstance(token, str):
        raise InvalidTokenError("Missing access token.")
    try:
        payload = jwt.decode(
            token,
            config.jwt_secret_key,
            algorithms=["HS256"],
            audience=config.jwt_audience,
            issuer=config.jwt_issuer,
            options={"require": ["sub", "exp", "iat", "iss", "aud", "typ", "role"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise InvalidTokenError("Session expired. Please sign in again.") from exc
    except jwt.InvalidTokenError as exc:
        raise InvalidTokenError("Invalid authentication token.") from exc

    if payload.get("typ") != "access":
        raise InvalidTokenError("Invalid token type.")
    if payload.get("role") not in {"user", "admin"}:
        raise InvalidTokenError("Invalid token role claim.")
    return payload


def issue_csrf_cookie(response: Response, config: AuthConfig, token: str | None = None) -> str:
    """Issue a readable double-submit CSRF cookie (never HttpOnly so SPA can echo header)."""
    csrf_value = token or generate_opaque_token(24)
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_value,
        max_age=config.refresh_token_expire_days * 86400,
        path="/",
        domain=config.cookie_domain,
        secure=config.cookie_secure,
        httponly=False,
        samesite=config.cookie_samesite,
    )
    return csrf_value


def set_auth_cookies(
    response: Response,
    *,
    access_token: str,
    access_expires_in: int,
    refresh_token: str,
    config: AuthConfig,
) -> str:
    """Set HttpOnly access & refresh cookies plus the double-submit CSRF cookie."""
    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=access_token,
        max_age=access_expires_in,
        path="/",
        domain=config.cookie_domain,
        secure=config.cookie_secure,
        httponly=True,
        samesite=config.cookie_samesite,
    )
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        max_age=config.refresh_token_expire_days * 86400,
        path="/api/auth",
        domain=config.cookie_domain,
        secure=config.cookie_secure,
        httponly=True,
        samesite=config.cookie_samesite,
    )
    return issue_csrf_cookie(response, config)


def clear_auth_cookies(response: Response, config: AuthConfig) -> None:
    """Expire auth cookies cleanly."""
    response.delete_cookie(
        key=ACCESS_COOKIE_NAME,
        path="/",
        domain=config.cookie_domain,
        secure=config.cookie_secure,
        httponly=True,
        samesite=config.cookie_samesite,
    )
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path="/api/auth",
        domain=config.cookie_domain,
        secure=config.cookie_secure,
        httponly=True,
        samesite=config.cookie_samesite,
    )
    response.delete_cookie(
        key=CSRF_COOKIE_NAME,
        path="/",
        domain=config.cookie_domain,
        secure=config.cookie_secure,
        httponly=False,
        samesite=config.cookie_samesite,
    )
