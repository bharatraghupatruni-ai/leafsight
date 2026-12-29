"""Environment-based configuration for LEAFSIGHT authentication and sessions."""

from __future__ import annotations

import os
from dataclasses import dataclass

try:
    from dotenv import load_dotenv

    load_dotenv(override=False)
except ImportError:
    pass


DEFAULT_CORS_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
)
MIN_JWT_SECRET_LENGTH = 32

ACCESS_COOKIE_NAME = "ls_access"
REFRESH_COOKIE_NAME = "ls_refresh"
CSRF_COOKIE_NAME = "ls_csrf"
CSRF_HEADER_NAME = "X-CSRF-Token"


class AuthConfigError(RuntimeError):
    """Raised when required authentication configuration is missing or unsafe."""


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_int(value: str | None, default: int, *, min_value: int = 1) -> int:
    if value is None or value.strip() == "":
        return default
    parsed = int(value.strip())
    if parsed < min_value:
        raise AuthConfigError(f"Expected integer >= {min_value}, got {parsed}.")
    return parsed


def _parse_origins(raw: str | None) -> tuple[str, ...]:
    if not raw or not raw.strip():
        return DEFAULT_CORS_ORIGINS
    origins = tuple(item.strip().rstrip("/") for item in raw.split(",") if item.strip())
    if not origins:
        return DEFAULT_CORS_ORIGINS
    if "*" in origins:
        raise AuthConfigError(
            "Wildcard '*' is forbidden in CORS_ORIGINS when credentialed cookies are enabled."
        )
    return origins


@dataclass(frozen=True)
class AuthConfig:
    app_env: str
    jwt_secret_key: str
    jwt_issuer: str = "leafsight-api"
    jwt_audience: str = "leafsight-web"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 14
    email_verify_expire_hours: int = 24
    password_reset_expire_minutes: int = 30
    cookie_secure: bool = False
    cookie_samesite: str = "lax"
    cookie_domain: str | None = None
    cors_origins: tuple[str, ...] = DEFAULT_CORS_ORIGINS
    frontend_url: str = "http://localhost:5173"
    dev_auth_echo_tokens: bool = False
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from: str = "no-reply@example.org"
    smtp_use_tls: bool = True

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @property
    def smtp_configured(self) -> bool:
        return bool(self.smtp_host and self.smtp_from)

    @property
    def allow_dev_token_echo(self) -> bool:
        # Never expose tokens in production or when SMTP is actually configured.
        return (
            not self.is_production
            and not self.smtp_configured
            and self.dev_auth_echo_tokens
        )


def get_cors_origins() -> list[str]:
    """Read CORS origins safely for FastAPI middleware without requiring JWT_SECRET_KEY."""
    return list(_parse_origins(os.getenv("CORS_ORIGINS")))


def get_auth_config() -> AuthConfig:
    """Build AuthConfig strictly from environment variables (no hardcoded secrets)."""
    app_env = os.getenv("APP_ENV", "development").strip().lower() or "development"
    secret = os.getenv("JWT_SECRET_KEY", "").strip()

    if not secret:
        raise AuthConfigError(
            "JWT_SECRET_KEY is not configured. Set a random secret (>= 32 characters) in your environment or .env file."
        )
    if len(secret) < MIN_JWT_SECRET_LENGTH:
        raise AuthConfigError(
            f"JWT_SECRET_KEY must be at least {MIN_JWT_SECRET_LENGTH} characters long."
        )

    samesite = os.getenv("AUTH_COOKIE_SAMESITE", "lax").strip().lower() or "lax"
    if samesite not in {"lax", "strict", "none"}:
        raise AuthConfigError("AUTH_COOKIE_SAMESITE must be 'lax', 'strict', or 'none'.")

    is_prod = app_env == "production"
    cookie_secure = _parse_bool(os.getenv("AUTH_COOKIE_SECURE"), default=is_prod)
    if samesite == "none" and not cookie_secure:
        raise AuthConfigError("AUTH_COOKIE_SAMESITE=none requires AUTH_COOKIE_SECURE=true.")

    cookie_domain = os.getenv("AUTH_COOKIE_DOMAIN", "").strip() or None
    frontend_url = (os.getenv("FRONTEND_URL", "http://localhost:5173").strip().rstrip("/")) or "http://localhost:5173"
    smtp_host = os.getenv("SMTP_HOST", "").strip() or None
    smtp_username = os.getenv("SMTP_USERNAME", "").strip() or None
    smtp_password = os.getenv("SMTP_PASSWORD", "") or None
    smtp_from = os.getenv("SMTP_FROM", "no-reply@example.org").strip() or "no-reply@example.org"

    return AuthConfig(
        app_env=app_env,
        jwt_secret_key=secret,
        jwt_issuer=os.getenv("JWT_ISSUER", "leafsight-api").strip() or "leafsight-api",
        jwt_audience=os.getenv("JWT_AUDIENCE", "leafsight-web").strip() or "leafsight-web",
        access_token_expire_minutes=_parse_int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES"), 15),
        refresh_token_expire_days=_parse_int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS"), 14),
        email_verify_expire_hours=_parse_int(os.getenv("EMAIL_VERIFY_EXPIRE_HOURS"), 24),
        password_reset_expire_minutes=_parse_int(os.getenv("PASSWORD_RESET_EXPIRE_MINUTES"), 30),
        cookie_secure=cookie_secure,
        cookie_samesite=samesite,
        cookie_domain=cookie_domain,
        cors_origins=_parse_origins(os.getenv("CORS_ORIGINS")),
        frontend_url=frontend_url,
        dev_auth_echo_tokens=_parse_bool(os.getenv("DEV_AUTH_ECHO_TOKENS"), default=False),
        smtp_host=smtp_host,
        smtp_port=_parse_int(os.getenv("SMTP_PORT"), 587),
        smtp_username=smtp_username,
        smtp_password=smtp_password,
        smtp_from=smtp_from,
        smtp_use_tls=_parse_bool(os.getenv("SMTP_USE_TLS"), default=True),
    )


def get_auth_runtime_flags() -> dict[str, bool]:
    """Return non-secret auth readiness flags safe to expose via /api/auth/status."""
    try:
        cfg = get_auth_config()
    except AuthConfigError:
        return {
            "auth_configured": False,
            "email_configured": False,
            "dev_token_echo": False,
        }
    return {
        "auth_configured": True,
        "email_configured": cfg.smtp_configured,
        "dev_token_echo": cfg.allow_dev_token_echo,
    }
