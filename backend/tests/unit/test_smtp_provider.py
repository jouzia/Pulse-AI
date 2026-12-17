import json
import smtplib
from unittest.mock import MagicMock

from app.core.config import get_settings
from app.core.states import NotificationChannel
from app.providers.registry import get_provider
from app.providers.smtp import SMTPEmailProvider


def test_smtp_provider_builds_and_sends_real_payload(monkeypatch):
    fake_server = MagicMock()
    smtp_cm = MagicMock()
    smtp_cm.__enter__.return_value = fake_server
    smtp_cls = MagicMock(return_value=smtp_cm)
    monkeypatch.setattr(smtplib, "SMTP", smtp_cls)

    provider = SMTPEmailProvider(
        host="smtp.example.com",
        port=587,
        username="sender@example.com",
        password="app-password",
        from_email="Pulse <sender@example.com>",
        use_tls=True,
    )

    result = provider.send(
        recipient="alice@example.com",
        job_id="job-123",
        event_id="evt_real_1",
        event_type="payment.succeeded",
        payload={"amount": 1499, "currency": "INR", "simulate_failure": "normal"},
    )

    assert result.success is True
    assert result.provider_message_id is not None
    assert result.error_message is None

    smtp_cls.assert_called_once_with("smtp.example.com", 587, timeout=10.0)
    fake_server.starttls.assert_called_once()
    fake_server.login.assert_called_once_with("sender@example.com", "app-password")
    fake_server.send_message.assert_called_once()

    sent_msg = fake_server.send_message.call_args.args[0]
    assert sent_msg["To"] == "alice@example.com"
    assert sent_msg["From"] == "Pulse <sender@example.com>"
    assert sent_msg["Subject"] == "[Pulse] payment.succeeded (evt_real_1)"

    body = sent_msg.get_content()
    assert "Event ID: evt_real_1" in body
    assert "Event Type: payment.succeeded" in body
    assert '"amount": 1499' in body
    assert "simulate_failure" not in body
    assert json.loads(body.split("Payload:\n", 1)[1]) == {
        "amount": 1499,
        "currency": "INR",
    }


def test_smtp_provider_returns_failure_on_smtp_exception(monkeypatch):
    def _boom(*_args, **_kwargs):
        raise smtplib.SMTPAuthenticationError(535, b"Invalid credentials")

    monkeypatch.setattr(smtplib, "SMTP", _boom)

    provider = SMTPEmailProvider(
        host="smtp.example.com",
        port=587,
        username="sender@example.com",
        password="bad",
    )

    result = provider.send(recipient="alice@example.com", job_id="job-123")
    assert result.success is False
    assert result.provider_message_id is None
    assert "smtp-email:" in (result.error_message or "")


def test_registry_uses_smtp_when_configured_and_falls_back_to_mock(monkeypatch):
    monkeypatch.delenv("SMTP_HOST", raising=False)
    monkeypatch.delenv("SMTP_USERNAME", raising=False)
    monkeypatch.delenv("SMTP_FROM_EMAIL", raising=False)
    get_settings.cache_clear()
    try:
        assert get_provider(NotificationChannel.EMAIL).name == "mock-email"

        monkeypatch.setenv("SMTP_HOST", "smtp.gmail.com")
        monkeypatch.setenv("SMTP_USERNAME", "user@gmail.com")
        get_settings.cache_clear()
        provider = get_provider(NotificationChannel.EMAIL)
        assert isinstance(provider, SMTPEmailProvider)
        assert provider.name == "smtp-email"
    finally:
        get_settings.cache_clear()
