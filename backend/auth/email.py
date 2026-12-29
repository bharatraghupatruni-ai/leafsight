"""Email delivery abstraction with SMTP implementation and honest unconfigured fallback."""

from __future__ import annotations

import logging
import smtplib
from abc import ABC, abstractmethod
from dataclasses import dataclass
from email.message import EmailMessage

from fastapi.concurrency import run_in_threadpool

from .config import AuthConfig

logger = logging.getLogger("leafsight.auth.email")


@dataclass(frozen=True)
class EmailDeliveryResult:
    sent: bool
    provider: str
    detail: str


class EmailProvider(ABC):
    """Abstract email delivery interface for auth flows."""

    @abstractmethod
    async def send_email(self, *, to_email: str, subject: str, text_body: str) -> EmailDeliveryResult:
        raise NotImplementedError


class UnconfiguredEmailProvider(EmailProvider):
    """Safe no-op provider used when SMTP credentials are absent. Never fakes delivery."""

    async def send_email(self, *, to_email: str, subject: str, text_body: str) -> EmailDeliveryResult:
        logger.info("Email provider not configured; skipped outbound email ('%s').", subject)
        return EmailDeliveryResult(
            sent=False,
            provider="unconfigured",
            detail="Email delivery is not configured on this server.",
        )


class SmtpEmailProvider(EmailProvider):
    """Standard SMTP email provider supporting STARTTLS."""

    def __init__(self, config: AuthConfig) -> None:
        self._config = config

    def _send_sync(self, *, to_email: str, subject: str, text_body: str) -> None:
        msg = EmailMessage()
        msg["From"] = self._config.smtp_from
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.set_content(text_body)

        with smtplib.SMTP(self._config.smtp_host, self._config.smtp_port, timeout=10) as server:
            if self._config.smtp_use_tls:
                server.starttls()
            if self._config.smtp_username:
                server.login(self._config.smtp_username, self._config.smtp_password or "")
            server.send_message(msg)

    async def send_email(self, *, to_email: str, subject: str, text_body: str) -> EmailDeliveryResult:
        try:
            await run_in_threadpool(
                self._send_sync,
                to_email=to_email,
                subject=subject,
                text_body=text_body,
            )
            return EmailDeliveryResult(sent=True, provider="smtp", detail="Email dispatched via SMTP.")
        except Exception as exc:
            logger.error("SMTP dispatch failed (%s).", type(exc).__name__)
            return EmailDeliveryResult(
                sent=False,
                provider="smtp",
                detail="Failed to deliver email via configured SMTP server.",
            )


def get_email_provider(config: AuthConfig) -> EmailProvider:
    if config.smtp_configured:
        return SmtpEmailProvider(config)
    return UnconfiguredEmailProvider()
