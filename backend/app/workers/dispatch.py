"""
Enqueueing helpers. Kept separate from app/workers/tasks.py so that
app/services/event_service.py (running in the API process) only needs a
thin function call to publish a job — not the worker's full processing
logic and its provider/DB dependencies at import time.

process_notification_job is imported lazily, inside the function, to
avoid a module-level circular import with celery_app.py (tasks.py imports
celery_app; celery_app.py imports tasks.py to register it).
"""

import asyncio
import uuid

import structlog

from app.core.config import get_settings
from app.core.states import NotificationChannel

logger = structlog.get_logger(__name__)

_LOCAL_TASKS: set[asyncio.Task[None]] = set()


def queue_for_channel(channel: NotificationChannel) -> str:
    """
    notifications.email / notifications.sms / notifications.push — one
    queue per channel, so a burst on one channel can't starve the others,
    and workers can be scaled per-channel later if needed.
    """
    return f"notifications.{channel.value}"


async def _run_local_job(
    job_id: uuid.UUID,
    channel: NotificationChannel,
    delay_seconds: float,
) -> None:
    from app.workers.tasks import _process_notification_job

    try:
        if delay_seconds > 0:
            await asyncio.sleep(delay_seconds)
        await _process_notification_job(job_id, channel)
    except asyncio.CancelledError:
        raise
    except Exception:  # noqa: BLE001 -- local background task must log, not crash loop
        logger.error(
            "local_job_execution_failed",
            job_id=str(job_id),
            channel=channel.value,
            exc_info=True,
        )


def _schedule_local_job(
    job_id: uuid.UUID,
    channel: NotificationChannel,
    countdown: float | None,
) -> None:
    settings = get_settings()
    delay = max(0.0, countdown or 0.0)
    if settings.local_retry_max_delay_seconds > 0:
        delay = min(delay, settings.local_retry_max_delay_seconds)

    loop = asyncio.get_running_loop()
    task = loop.create_task(_run_local_job(job_id, channel, delay))
    _LOCAL_TASKS.add(task)
    task.add_done_callback(_LOCAL_TASKS.discard)


async def cancel_local_tasks() -> None:
    tasks = list(_LOCAL_TASKS)
    for task in tasks:
        task.cancel()
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)


def enqueue_notification_job(
    job_id: uuid.UUID,
    channel: NotificationChannel,
    countdown: float | None = None,
) -> None:
    if get_settings().local_prototype:
        _schedule_local_job(job_id, channel, countdown)
        return

    from app.workers.tasks import process_notification_job

    kwargs = {}
    if countdown is not None:
        kwargs["countdown"] = countdown

    process_notification_job.apply_async(
        args=[str(job_id), channel.value], queue=queue_for_channel(channel), **kwargs
    )
