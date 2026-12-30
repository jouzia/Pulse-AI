import pytest

from app.core.rate_limiter import InMemoryRateLimiter
from app.core.states import NotificationChannel


@pytest.mark.asyncio
async def test_in_memory_rate_limiter_enforces_capacity():
    limiter = InMemoryRateLimiter(
        limits_per_minute={
            NotificationChannel.EMAIL: 2,
            NotificationChannel.SMS: 0,
            NotificationChannel.PUSH: 1,
        }
    )

    assert await limiter.allow(NotificationChannel.EMAIL) is True
    assert await limiter.allow(NotificationChannel.EMAIL) is True
    assert await limiter.allow(NotificationChannel.EMAIL) is False

    # 0 or negative limit is treated as unlimited (matches Redis RateLimiter)
    assert await limiter.allow(NotificationChannel.SMS) is True
    assert await limiter.allow(NotificationChannel.SMS) is True

    await limiter.aclose()
