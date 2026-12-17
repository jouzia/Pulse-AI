"""
Real SMTP email provider using Python's built-in smtplib and email.message.

Delivers actual emails containing the event metadata and JSON payload.
SMTP failures are caught and returned as ProviderResult(success=False) so
Pulse's retry policy and dead-letter queue handle transient/permanent outages.
"""

from __future__ import annotations

from email.message import EmailMessage
from email.utils import make_msgid
import json
import smtplib
from typing import TYPE_CHECKING

from app.providers.base import NotificationProvider, ProviderResult

if TYPE_CHECKING:
    from app.core.config import Settings


class SMTPEmailProvider(NotificationProvider):
    name = "smtp-email"

    def __init__(
        self,
        *,
        host: str,
        port: int = 587,
        username: str = "",
        password: str = "",
        from_email: str = "",
        use_tls: bool = True,
        use_ssl: bool = False,
        timeout_seconds: float = 10.0,
    ) -> None:
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.from_email = from_email or username
        self.use_tls = use_tls
        self.use_ssl = use_ssl
        self.timeout_seconds = timeout_seconds

    @classmethod
    def from_settings(cls, settings: Settings) -> SMTPEmailProvider:
        return cls(
            host=settings.smtp_host.strip(),
            port=settings.smtp_port,
            username=settings.smtp_username.strip(),
            password=settings.smtp_password,
            from_email=settings.smtp_from_email.strip() or settings.smtp_username.strip(),
            use_tls=settings.smtp_use_tls,
            use_ssl=settings.smtp_use_ssl,
            timeout_seconds=settings.smtp_timeout_seconds,
        )

    def _build_message(
        self,
        *,
        recipient: str,
        job_id: str,
        event_id: str | None,
        event_type: str | None,
        payload: dict | None,
    ) -> tuple[EmailMessage, str]:
        clean_payload = {
            k: v for k, v in (payload or {}).items() if k != "simulate_failure"
        }
        custom_subject = clean_payload.get("subject")
        if isinstance(custom_subject, str) and custom_subject.strip():
            subject = custom_subject.strip()
        else:
            label = event_type or "Notification"
            ref = event_id or job_id
            subject = f"[Pulse] {label} ({ref})"

        body_lines = [
            f"Event ID: {event_id or 'n/a'}",
            f"Event Type: {event_type or 'n/a'}",
            f"Job ID: {job_id}",
            "",
        ]
        custom_message = clean_payload.get("message")
        if isinstance(custom_message, str) and custom_message.strip():
            body_lines.extend([custom_message.strip(), ""])

        body_lines.append("Payload:")
        body_lines.append(json.dumps(clean_payload, indent=2, sort_keys=True, default=str))

        message_id = make_msgid()
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = self.from_email
        msg["To"] = recipient
        msg["Message-ID"] = message_id
        msg.set_content("\n".join(body_lines))
        return msg, message_id

    def send(
        self,
        *,
        recipient: str,
        job_id: str,
        event_id: str | None = None,
        event_type: str | None = None,
        payload: dict | None = None,
    ) -> ProviderResult:
        msg, message_id = self._build_message(
            recipient=recipient,
            job_id=job_id,
            event_id=event_id,
            event_type=event_type,
            payload=payload,
        )
        try:
            if self.use_ssl:
                with smtplib.SMTP_SSL(
                    self.host, self.port, timeout=self.timeout_seconds
                ) as server:
                    if self.username:
                        server.login(self.username, self.password)
                    server.send_message(msg)
            else:
                with smtplib.SMTP(
                    self.host, self.port, timeout=self.timeout_seconds
                ) as server:
                    if self.use_tls:
                        server.starttls()
                    if self.username:
                        server.login(self.username, self.password)
                    server.send_message(msg)
        except (smtplib.SMTPException, OSError) as exc:
            return ProviderResult(
                success=False,
                error_message=f"{self.name}: {exc}",
            )

        return ProviderResult(success=True, provider_message_id=message_id)
