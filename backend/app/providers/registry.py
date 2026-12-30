"""
The only place a channel gets mapped to a provider instance. Workers call
get_provider(channel); no if/elif chains on channel anywhere else.

Swapping a mock for a real provider later (e.g. real email via SES) means
changing exactly one line here, not touching worker logic.
"""

from app.core.config import get_settings
from app.core.states import NotificationChannel
from app.providers.base import NotificationProvider
from app.providers.mock import MockEmailProvider, MockPushProvider, MockSMSProvider
from app.providers.smtp import SMTPEmailProvider

_DEFAULT_EMAIL_PROVIDER: NotificationProvider = MockEmailProvider()

_PROVIDERS: dict[NotificationChannel, NotificationProvider] = {
    NotificationChannel.EMAIL: _DEFAULT_EMAIL_PROVIDER,
    NotificationChannel.SMS: MockSMSProvider(),
    NotificationChannel.PUSH: MockPushProvider(),
}


def get_provider(channel: NotificationChannel) -> NotificationProvider:
    provider = _PROVIDERS[channel]
    if channel == NotificationChannel.EMAIL and provider is _DEFAULT_EMAIL_PROVIDER:
        settings = get_settings()
        if settings.smtp_configured:
            return SMTPEmailProvider.from_settings(settings)
    return provider
