"""Celery application factory with task routing and beat schedule."""

from __future__ import annotations

from typing import Any

import structlog
from celery import Celery
from celery.signals import task_failure

from app.core.config import get_settings

logger = structlog.get_logger(__name__)


def create_celery() -> Celery:
    """Create and configure the Celery application."""
    settings = get_settings()

    app = Celery(
        "nyayaeval",
        broker=settings.redis.CELERY_BROKER_URL,
        backend=settings.redis.CELERY_RESULT_BACKEND,
    )

    app.conf.update(
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        timezone="Asia/Kolkata",
        enable_utc=True,
        task_track_started=True,
        task_acks_late=True,
        worker_prefetch_multiplier=1,
        task_routes={
            "app.workers.tasks.process_document": {"queue": "llm"},
            "app.workers.tasks.run_extraction": {"queue": "llm"},
            "app.workers.tasks.run_fraud_scan": {"queue": "fraud"},
            "app.workers.tasks.run_evaluation": {"queue": "llm"},
            "app.workers.tasks.trigger_report": {"queue": "reports"},
            "app.workers.tasks.learning_feedback_loop": {"queue": "reports"},
        },
        beat_schedule={
            "weekly-learning-review": {
                "task": "app.workers.tasks.learning_feedback_loop",
                "schedule": 604800.0,  # 7 days in seconds
                "args": [],
            },
        },
        result_expires=3600,
        task_soft_time_limit=600,
        task_time_limit=900,
        task_always_eager=settings.CELERY_TASK_ALWAYS_EAGER,
        task_eager_propagates=True,
    )

    app.autodiscover_tasks(["app.workers"])
    return app


celery_app: Celery = create_celery()



@task_failure.connect
def on_task_failure(
    sender: Any = None, task_id: str | None = None, exception: Exception | None = None, _traceback: Any = None, **_kwargs: Any
) -> None:
    """Log structured error on any task failure."""
    logger.error(
        "celery_task_failed",
        task_name=sender.name if sender else "unknown",
        task_id=task_id,
        exception=str(exception),
    )
