"""Celery tasks and transactional outbox relay."""

import asyncio
from datetime import timedelta
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.core.database import utc_now
from app.core.logging import configure_logging, get_logger
from app.models.entities import OutboxEvent
from app.models.enums import OutboxStatus
from app.services.workflow_service import WorkflowService
from app.workers.celery_app import celery_app

logger = get_logger(__name__)


def _run_async(coro):
    """Run an async coroutine cleanly inside a synchronous Celery worker."""
    return asyncio.run(coro)


async def _execute_outbox_event(outbox_id: uuid.UUID) -> str:
    settings = get_settings()
    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as db:
            event = await db.get(OutboxEvent, outbox_id)
            if event is None or event.status == OutboxStatus.PROCESSED.value:
                return "already_processed"

            now = utc_now()
            if event.next_attempt_at and event.next_attempt_at > now + timedelta(seconds=2):
                return "scheduled_for_future"

            event.status = OutboxStatus.PROCESSING.value
            await db.commit()

            wf = WorkflowService(db, settings)
            try:
                if event.event_type == "call.initiate":
                    call_id = uuid.UUID(event.payload["call_id"])
                    await wf.execute_outbound_call(call_id)
                elif event.event_type == "whatsapp.send":
                    wa_id = uuid.UUID(event.payload["whatsapp_message_id"])
                    await wf.deliver_whatsapp_message(wa_id)
                else:
                    logger.warning("unknown_outbox_event_type", event_type=event.event_type)

                event.status = OutboxStatus.PROCESSED.value
                event.processed_at = utc_now()
                await db.commit()
                return "processed"
            except Exception as exc:
                event.retry_count += 1
                event.last_error = str(exc)
                if event.retry_count >= event.max_retries:
                    event.status = OutboxStatus.DEAD_LETTER.value
                else:
                    delay_seconds = min(300, (2 ** event.retry_count) * 10)
                    event.status = OutboxStatus.FAILED.value
                    event.next_attempt_at = utc_now() + timedelta(seconds=delay_seconds)
                await db.commit()
                raise
    finally:
        await engine.dispose()


async def _relay_due_events() -> int:
    settings = get_settings()
    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    dispatched = 0
    try:
        async with factory() as db:
            now = utc_now()
            stmt = (
                select(OutboxEvent)
                .where(
                    OutboxEvent.status.in_([OutboxStatus.PENDING.value, OutboxStatus.FAILED.value]),
                    OutboxEvent.next_attempt_at <= now,
                )
                .order_by(OutboxEvent.created_at.asc())
                .limit(25)
            )
            events = (await db.execute(stmt)).scalars().all()
            for ev in events:
                process_outbox_event.delay(str(ev.id))
                dispatched += 1
        return dispatched
    finally:
        await engine.dispose()


@celery_app.task(
    bind=True,
    name="app.workers.tasks.process_outbox_event",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=120,
    max_retries=3,
)
def process_outbox_event(self, outbox_id: str) -> str:
    configure_logging(get_settings().log_level)
    return _run_async(_execute_outbox_event(uuid.UUID(outbox_id)))


@celery_app.task(name="app.workers.tasks.relay_outbox_events")
def relay_outbox_events() -> int:
    configure_logging(get_settings().log_level)
    return _run_async(_relay_due_events())


def enqueue_outbox_dispatch(outbox_id: uuid.UUID, countdown_seconds: float = 0.0) -> bool:
    """Enqueue an outbox event to Celery without blocking HTTP requests."""
    settings = get_settings()
    if settings.environment == "test":
        return False
    try:
        if countdown_seconds > 0:
            process_outbox_event.apply_async(
                args=[str(outbox_id)], countdown=int(countdown_seconds)
            )
        else:
            process_outbox_event.delay(str(outbox_id))
        return True
    except Exception as exc:
        logger.warning("celery_enqueue_unavailable", outbox_id=str(outbox_id), error=str(exc))
        return False
