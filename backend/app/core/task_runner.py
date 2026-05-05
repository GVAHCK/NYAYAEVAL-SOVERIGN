"""Task dispatch helper with Celery-or-inline fallback for local dev."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from uuid import uuid4

import structlog

from app.core.config import get_settings

logger = structlog.get_logger(__name__)


def dispatch_task(task, *args, **kwargs):
    """Send task to Celery, or execute inline when broker is unavailable."""
    settings = get_settings()

    if settings.CELERY_TASK_ALWAYS_EAGER:
        logger.info("task_dispatch_inline_forced", task=task.name)
        try:
            loop = asyncio.get_running_loop()
            loop.run_in_executor(None, lambda: task(*args, **kwargs))
        except RuntimeError:
            task(*args, **kwargs)
        return SimpleNamespace(id=f"inline-{uuid4()}")

    try:
        result = task.delay(*args, **kwargs)
        return result
    except Exception as exc:
        logger.warning("task_dispatch_fallback_inline", task=task.name, error=str(exc))
        try:
            loop = asyncio.get_running_loop()
            loop.run_in_executor(None, lambda: task(*args, **kwargs))
        except RuntimeError:
            task(*args, **kwargs)
        return SimpleNamespace(id=f"inline-{uuid4()}")
