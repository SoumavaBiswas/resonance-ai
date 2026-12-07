"""Celery application configuration and Beat schedule."""

from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "ai_feedback_worker",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    broker_connection_retry_on_startup=False,
    broker_transport_options={"max_retries": 1, "socket_connect_timeout": 0.5},
    result_backend_transport_options={"retry_policy": {"max_retries": 1}},
    beat_schedule={
        "relay-pending-outbox-events": {
            "task": "app.workers.tasks.relay_outbox_events",
            "schedule": 10.0,
        },
    },
)
