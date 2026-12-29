"""Authentication and account-management business logic."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from fastapi import HTTPException, status

from backend.db.client import utc_now

from .config import AuthConfig
from .email import EmailProvider, get_email_provider
from .repository import AuthRepository, serialize_admin_activity, serialize_public_user
from .security import (
    create_access_token,
    generate_opaque_token,
    hash_opaque_token,
    hash_password,
    validate_email_address,
    validate_password_policy,
    verify_password,
)

logger = logging.getLogger("leafsight.auth.service")

GENERIC_REGISTER_MESSAGE = (
    "If this email is eligible for registration, a verification step has been prepared. "
    "Check your inbox to verify your account before signing in."
)
GENERIC_RESEND_MESSAGE = (
    "If an unverified account matches that email, a fresh verification message has been prepared."
)
GENERIC_FORGOT_MESSAGE = (
    "If an account exists for that email address, a password reset link has been prepared."
)


@dataclass(frozen=True)
class SessionBundle:
    user: dict[str, Any]
    access_token: str
    access_expires_in: int
    refresh_token: str


class AuthService:
    """Encapsulates all auth, session, verification, recovery, profile, and admin flows."""

    def __init__(
        self,
        *,
        config: AuthConfig,
        repo: AuthRepository | None = None,
        email_provider: EmailProvider | None = None,
    ) -> None:
        self.config = config
        self.repo = repo or AuthRepository()
        self.email_provider = email_provider or get_email_provider(config)

    async def _issue_single_use_token(self, *, user_id: Any, purpose: str) -> str:
        now = utc_now()
        await self.repo.invalidate_unused_tokens(user_id, purpose, now=now)
        raw_token = generate_opaque_token(32)
        if purpose == "email_verification":
            expires_at = now + timedelta(hours=self.config.email_verify_expire_hours)
        else:
            expires_at = now + timedelta(minutes=self.config.password_reset_expire_minutes)
        await self.repo.store_auth_token(
            user_id=user_id,
            purpose=purpose,
            token_hash=hash_opaque_token(raw_token),
            expires_at=expires_at,
            now=now,
        )
        return raw_token

    async def _issue_session(
        self,
        user_doc: dict[str, Any],
        *,
        family_id: str | None = None,
        user_agent: str | None = None,
        ip_address: str | None = None,
    ) -> SessionBundle:
        now = utc_now()
        user_id = user_doc["_id"]
        role = user_doc.get("role", "user")
        access_token, access_expires_in = create_access_token(
            user_id=str(user_id),
            role=role,
            config=self.config,
            now=now,
        )
        refresh_token = generate_opaque_token(32)
        await self.repo.create_refresh_session(
            user_id=user_id,
            family_id=family_id or uuid.uuid4().hex,
            token_hash=hash_opaque_token(refresh_token),
            expires_at=now + timedelta(days=self.config.refresh_token_expire_days),
            user_agent=user_agent,
            ip_address=ip_address,
            now=now,
        )
        return SessionBundle(
            user=serialize_public_user(user_doc),
            access_token=access_token,
            access_expires_in=access_expires_in,
            refresh_token=refresh_token,
        )

    async def _send_verification_email(self, *, to_email: str, raw_token: str):
        verify_url = f"{self.config.frontend_url}/verify-email?token={raw_token}"
        body = (
            "Hello,\n\n"
            "Verify your LEAFSIGHT account by opening the link below:\n"
            f"{verify_url}\n\n"
            f"This single-use link expires in {self.config.email_verify_expire_hours} hours.\n"
            "If you did not request an account, you can safely ignore this message.\n"
        )
        return await self.email_provider.send_email(
            to_email=to_email,
            subject="Verify your LEAFSIGHT email address",
            text_body=body,
        )

    async def _send_reset_email(self, *, to_email: str, raw_token: str):
        reset_url = f"{self.config.frontend_url}/reset-password?token={raw_token}"
        body = (
            "Hello,\n\n"
            "Reset your LEAFSIGHT password using the single-use link below:\n"
            f"{reset_url}\n\n"
            f"This link expires in {self.config.password_reset_expire_minutes} minutes.\n"
            "If you did not request a password reset, you can safely ignore this message.\n"
        )
        return await self.email_provider.send_email(
            to_email=to_email,
            subject="Reset your LEAFSIGHT password",
            text_body=body,
        )

    # --- Registration & Email Verification ---

    async def register_user(
        self,
        *,
        full_name: str,
        email: str,
        password: str,
        confirm_password: str | None = None,
        terms_accepted: bool | None = True,
    ) -> dict[str, Any]:
        if terms_accepted is False:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Please accept the terms of service to create an account.",
            )
        try:
            normalized_email = validate_email_address(email)
            validate_password_policy(password, email=normalized_email)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

        if confirm_password is not None and confirm_password != password:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Passwords do not match.",
            )

        clean_name = full_name.strip()
        if len(clean_name) < 2:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Enter your full name.",
            )

        existing = await self.repo.find_user_by_email(normalized_email)
        if existing is not None:
            # Perform dummy hash work so duplicate registration timing matches fresh registration.
            hash_password(password)
            logger.info("Registration attempted for an existing email (generic response returned).")
            return {
                "message": GENERIC_REGISTER_MESSAGE,
                "email_sent": False if not self.config.smtp_configured else True,
                "email_provider": "smtp" if self.config.smtp_configured else "unconfigured",
                "dev_token": None,
            }

        pw_hash = hash_password(password)
        created = await self.repo.create_user(
            email=normalized_email,
            full_name=clean_name,
            password_hash=pw_hash,
            email_verified=False,
        )
        if created is None:
            return {
                "message": GENERIC_REGISTER_MESSAGE,
                "email_sent": False if not self.config.smtp_configured else True,
                "email_provider": "smtp" if self.config.smtp_configured else "unconfigured",
                "dev_token": None,
            }

        raw_token = await self._issue_single_use_token(
            user_id=created["_id"],
            purpose="email_verification",
        )
        delivery = await self._send_verification_email(
            to_email=normalized_email,
            raw_token=raw_token,
        )

        msg = GENERIC_REGISTER_MESSAGE
        if not delivery.sent and delivery.provider == "unconfigured":
            msg = (
                "Account created, but email delivery is not configured on this server. "
                "Verification email was NOT sent."
            )

        return {
            "message": msg,
            "email_sent": delivery.sent,
            "email_provider": delivery.provider,
            "dev_token": raw_token if self.config.allow_dev_token_echo else None,
        }

    async def verify_email(self, *, raw_token: str) -> dict[str, Any]:
        token_hash = hash_opaque_token(raw_token.strip())
        consumed = await self.repo.consume_auth_token(
            token_hash=token_hash,
            purpose="email_verification",
        )
        if consumed is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Verification link is invalid, expired, or has already been used.",
            )

        updated = await self.repo.mark_email_verified(consumed["user_id"])
        if updated is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Account associated with this verification token was not found.",
            )

        return {
            "message": "Email verified successfully. You may now sign in to your account.",
        }

    async def resend_verification(self, *, email: str) -> dict[str, Any]:
        try:
            normalized_email = validate_email_address(email)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

        user_doc = await self.repo.find_user_by_email(normalized_email)
        if user_doc is None or user_doc.get("email_verified") or not user_doc.get("is_active", True):
            return {
                "message": GENERIC_RESEND_MESSAGE,
                "email_sent": False if not self.config.smtp_configured else True,
                "email_provider": "smtp" if self.config.smtp_configured else "unconfigured",
                "dev_token": None,
            }

        raw_token = await self._issue_single_use_token(
            user_id=user_doc["_id"],
            purpose="email_verification",
        )
        delivery = await self._send_verification_email(
            to_email=normalized_email,
            raw_token=raw_token,
        )
        msg = GENERIC_RESEND_MESSAGE
        if not delivery.sent and delivery.provider == "unconfigured":
            msg = "Email delivery is not configured on this server. No verification email was sent."
        return {
            "message": msg,
            "email_sent": delivery.sent,
            "email_provider": delivery.provider,
            "dev_token": raw_token if self.config.allow_dev_token_echo else None,
        }

    # --- Login, Refresh Rotation, Logout ---

    async def login_user(
        self,
        *,
        email: str,
        password: str,
        user_agent: str | None = None,
        ip_address: str | None = None,
    ) -> SessionBundle:
        try:
            normalized_email = validate_email_address(email)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

        user_doc = await self.repo.find_user_by_email(normalized_email)
        pw_hash = user_doc.get("password_hash") if user_doc else None
        is_valid, needs_rehash = verify_password(pw_hash, password)

        if user_doc is None or not is_valid:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
            )

        if not user_doc.get("is_active", True):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This account has been disabled. Contact an administrator.",
            )

        if not user_doc.get("email_verified", False):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Please verify your email address before signing in.",
            )

        if needs_rehash:
            updated = await self.repo.update_user_password(user_doc["_id"], hash_password(password))
            if updated is not None:
                user_doc = updated

        return await self._issue_session(
            user_doc,
            user_agent=user_agent,
            ip_address=ip_address,
        )

    async def refresh_session(
        self,
        *,
        raw_refresh_token: str | None,
        user_agent: str | None = None,
        ip_address: str | None = None,
    ) -> SessionBundle:
        if not raw_refresh_token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh session missing. Please sign in again.",
            )

        now = utc_now()
        old_hash = hash_opaque_token(raw_refresh_token)
        existing = await self.repo.find_refresh_session(old_hash)
        if existing is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid session. Please sign in again.",
            )

        # Reuse detection: presenting an already-revoked token revokes the entire token family.
        if existing.get("revoked_at") is not None:
            await self.repo.revoke_session_family(existing["family_id"], now=now)
            logger.warning("Detected refresh-token reuse; revoked session family.")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Session was revoked for security. Please sign in again.",
            )

        if existing["expires_at"] <= now:
            await self.repo.revoke_session_by_hash(old_hash, now=now)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Session expired. Please sign in again.",
            )

        user_doc = await self.repo.find_user_by_id(existing["user_id"])
        if user_doc is None or not user_doc.get("is_active", True) or not user_doc.get("email_verified", False):
            await self.repo.revoke_session_family(existing["family_id"], now=now)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Account is inactive or unverified. Please sign in again.",
            )

        new_refresh_token = generate_opaque_token(32)
        new_hash = hash_opaque_token(new_refresh_token)
        rotated = await self.repo.rotate_refresh_session_atomic(
            old_token_hash=old_hash,
            new_token_hash=new_hash,
            now=now,
        )
        if rotated is None:
            # Concurrent replay hit the same token: revoke family defensively.
            await self.repo.revoke_session_family(existing["family_id"], now=now)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Session refresh conflict. Please sign in again.",
            )

        access_token, access_expires_in = create_access_token(
            user_id=str(user_doc["_id"]),
            role=user_doc.get("role", "user"),
            config=self.config,
            now=now,
        )
        await self.repo.create_refresh_session(
            user_id=user_doc["_id"],
            family_id=existing["family_id"],
            token_hash=new_hash,
            expires_at=now + timedelta(days=self.config.refresh_token_expire_days),
            user_agent=user_agent,
            ip_address=ip_address,
            now=now,
        )
        return SessionBundle(
            user=serialize_public_user(user_doc),
            access_token=access_token,
            access_expires_in=access_expires_in,
            refresh_token=new_refresh_token,
        )

    async def logout_user(self, *, raw_refresh_token: str | None) -> None:
        if not raw_refresh_token:
            return
        token_hash = hash_opaque_token(raw_refresh_token)
        existing = await self.repo.find_refresh_session(token_hash)
        if existing is not None:
            await self.repo.revoke_session_family(existing["family_id"])
        else:
            await self.repo.revoke_session_by_hash(token_hash)

    # --- Forgot / Reset Password ---

    async def forgot_password(self, *, email: str) -> dict[str, Any]:
        try:
            normalized_email = validate_email_address(email)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

        user_doc = await self.repo.find_user_by_email(normalized_email)
        if user_doc is None or not user_doc.get("is_active", True):
            return {
                "message": GENERIC_FORGOT_MESSAGE,
                "email_sent": False if not self.config.smtp_configured else True,
                "email_provider": "smtp" if self.config.smtp_configured else "unconfigured",
                "dev_token": None,
            }

        raw_token = await self._issue_single_use_token(
            user_id=user_doc["_id"],
            purpose="password_reset",
        )
        delivery = await self._send_reset_email(
            to_email=normalized_email,
            raw_token=raw_token,
        )
        msg = GENERIC_FORGOT_MESSAGE
        if not delivery.sent and delivery.provider == "unconfigured":
            msg = "Email delivery is not configured on this server. No password reset email was sent."

        return {
            "message": msg,
            "email_sent": delivery.sent,
            "email_provider": delivery.provider,
            "dev_token": raw_token if self.config.allow_dev_token_echo else None,
        }

    async def reset_password(
        self,
        *,
        raw_token: str,
        new_password: str,
        confirm_password: str | None = None,
    ) -> dict[str, Any]:
        if confirm_password is not None and confirm_password != new_password:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Passwords do not match.",
            )
        try:
            validate_password_policy(new_password)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

        token_hash = hash_opaque_token(raw_token.strip())
        consumed = await self.repo.consume_auth_token(
            token_hash=token_hash,
            purpose="password_reset",
        )
        if consumed is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Password reset link is invalid, expired, or has already been used.",
            )

        user_doc = await self.repo.find_user_by_id(consumed["user_id"])
        if user_doc is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Account associated with this reset token was not found.",
            )

        await self.repo.update_user_password(user_doc["_id"], hash_password(new_password))
        # Revoke all existing refresh sessions on password reset.
        await self.repo.revoke_all_user_sessions(user_doc["_id"])
        return {
            "message": "Password reset complete. All active sessions have been signed out.",
        }

    # --- Profile & Password Change ---

    async def update_profile(
        self,
        *,
        user_id: str,
        full_name: str | None = None,
        avatar_url: str | None = None,
        store_images: bool | None = None,
    ) -> dict[str, Any]:
        updates: dict[str, Any] = {}
        if full_name is not None:
            cleaned = full_name.strip()
            if len(cleaned) < 2:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Full name must be at least 2 characters.",
                )
            updates["full_name"] = cleaned
        if avatar_url is not None:
            cleaned_url = avatar_url.strip()
            if cleaned_url and not (
                cleaned_url.startswith("https://") or cleaned_url.startswith("http://")
            ):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Avatar URL must use http:// or https://.",
                )
            updates["avatar_url"] = cleaned_url or None
        if store_images is not None:
            updates["store_images"] = bool(store_images)

        updated = await self.repo.update_user_profile(user_id, updates)
        if updated is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
        return serialize_public_user(updated)

    async def change_password(
        self,
        *,
        user_doc: dict[str, Any],
        current_password: str,
        new_password: str,
        confirm_password: str | None = None,
    ) -> dict[str, Any]:
        is_valid, _ = verify_password(user_doc.get("password_hash"), current_password)
        if not is_valid:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Current password is incorrect.",
            )
        if confirm_password is not None and confirm_password != new_password:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Passwords do not match.",
            )
        try:
            validate_password_policy(new_password, email=user_doc.get("email"))
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        if current_password == new_password:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="New password must be different from your current password.",
            )

        await self.repo.update_user_password(user_doc["_id"], hash_password(new_password))
        # Revoke all refresh sessions so stolen devices lose refresh access immediately.
        await self.repo.revoke_all_user_sessions(user_doc["_id"])
        return {
            "message": "Password updated. Please sign in again with your new password.",
        }

    # --- Admin Operations ---

    async def admin_list_users(self, *, limit: int = 100) -> list[dict[str, Any]]:
        docs = await self.repo.list_users(limit=min(max(limit, 1), 200))
        return [serialize_public_user(d) for d in docs]

    async def admin_set_user_status(
        self,
        *,
        admin_user: dict[str, Any],
        target_user_id: str,
        is_active: bool,
    ) -> dict[str, Any]:
        if str(admin_user["_id"]) == str(target_user_id) and not is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Administrators cannot disable their own account.",
            )
        updated = await self.repo.update_user_status(target_user_id, is_active)
        if updated is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
        if not is_active:
            await self.repo.revoke_all_user_sessions(updated["_id"])
        await self.repo.append_admin_activity(
            admin_id=admin_user["_id"],
            action="user.status.updated",
            target_type="user",
            target_id=str(updated["_id"]),
            metadata={"is_active": bool(is_active)},
        )
        return serialize_public_user(updated)

    async def admin_set_user_role(
        self,
        *,
        admin_user: dict[str, Any],
        target_user_id: str,
        role: str,
    ) -> dict[str, Any]:
        if str(admin_user["_id"]) == str(target_user_id) and role != "admin":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Administrators cannot demote their own account.",
            )
        updated = await self.repo.update_user_role(target_user_id, role)
        if updated is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
        await self.repo.append_admin_activity(
            admin_id=admin_user["_id"],
            action="user.role.updated",
            target_type="user",
            target_id=str(updated["_id"]),
            metadata={"role": role},
        )
        return serialize_public_user(updated)

    async def admin_list_activity(self, *, limit: int = 100) -> list[dict[str, Any]]:
        docs = await self.repo.list_admin_activity(limit=min(max(limit, 1), 200))
        return [serialize_admin_activity(d) for d in docs]
