"""Call Management, Transcript, and Interactive Simulation API routes."""

from datetime import datetime
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    AnyAuthenticatedUser,
    IdempotencyHeader,
    OperatorOrAdmin,
    enforce_rate_limit,
)
from app.core.config import Settings, get_settings
from app.core.database import get_async_session_factory, get_db, utc_now
from app.core.exceptions import ValidationError
from app.schemas import (
    CallDetailOut,
    ConversationMessageOut,
    ConversationSessionOut,
    CreateCallRequest,
    DoNotCallUpdate,
    PaginatedCallsOut,
    SimulateTurnRequest,
    SimulateTurnResponse,
)
from app.services.call_service import CallService
from app.services.workflow_service import WorkflowService
from app.workers.tasks import enqueue_outbox_dispatch

router = APIRouter(tags=["Calls & Conversations"], dependencies=[Depends(enforce_rate_limit)])


async def _in_process_call_fallback(outbox_id: uuid.UUID, call_id: uuid.UUID) -> None:
    """Fallback async runner when Celery/Redis is offline during standalone local dev."""
    factory = get_async_session_factory()
    async with factory() as db:
        wf = WorkflowService(db, get_settings())
        await wf.execute_outbound_call(call_id)
        from app.models.entities import OutboxEvent
        from app.models.enums import OutboxStatus

        ev = await db.get(OutboxEvent, outbox_id)
        if ev:
            ev.status = OutboxStatus.PROCESSED.value
            ev.processed_at = utc_now()
            await db.commit()


@router.post("/calls", response_model=CallDetailOut, status_code=status.HTTP_201_CREATED)
async def create_call(
    payload: CreateCallRequest,
    background_tasks: BackgroundTasks,
    user: OperatorOrAdmin,
    idempotency_key: IdempotencyHeader = None,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> CallDetailOut:
    service = CallService(db, settings)
    call, outbox, was_replayed = await service.create_call(
        payload, actor=user, header_idempotency_key=idempotency_key
    )
    if not was_replayed and outbox is not None:
        countdown = 0.0
        if call.scheduled_at:
            countdown = max(0.0, (call.scheduled_at - utc_now()).total_seconds())
        enqueued = enqueue_outbox_dispatch(outbox.id, countdown_seconds=countdown)
        if not enqueued and countdown <= 1.0 and settings.environment != "test":
            background_tasks.add_task(_in_process_call_fallback, outbox.id, call.id)

    return CallDetailOut.model_validate(call)


@router.get("/calls", response_model=PaginatedCallsOut)
async def list_calls(
    user: AnyAuthenticatedUser,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    sentiment: str | None = Query(default=None),
    hotel_name: str | None = Query(default=None),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    is_simulated: bool | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PaginatedCallsOut:
    service = CallService(db, settings)
    return await service.list_calls(
        page=page,
        page_size=page_size,
        search=search,
        status=status_filter,
        sentiment=sentiment,
        hotel_name=hotel_name,
        date_from=date_from,
        date_to=date_to,
        is_simulated=is_simulated,
    )


@router.get("/calls/{call_id}", response_model=CallDetailOut)
async def get_call(
    call_id: uuid.UUID,
    user: AnyAuthenticatedUser,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> CallDetailOut:
    call = await CallService(db, settings).get_call_detail(call_id)
    return CallDetailOut.model_validate(call)


@router.post("/calls/{call_id}/retry", response_model=CallDetailOut)
async def retry_call(
    call_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    user: OperatorOrAdmin,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> CallDetailOut:
    call, outbox = await CallService(db, settings).retry_call(call_id, actor=user)
    enqueued = enqueue_outbox_dispatch(outbox.id)
    if not enqueued and settings.environment != "test":
        background_tasks.add_task(_in_process_call_fallback, outbox.id, call.id)
    return CallDetailOut.model_validate(call)


@router.post("/calls/{call_id}/cancel", response_model=CallDetailOut)
async def cancel_call(
    call_id: uuid.UUID,
    user: OperatorOrAdmin,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> CallDetailOut:
    call = await CallService(db, settings).cancel_call(call_id, actor=user)
    return CallDetailOut.model_validate(call)


@router.get("/calls/{call_id}/transcript", response_model=list[ConversationMessageOut])
async def get_call_transcript(
    call_id: uuid.UUID,
    user: AnyAuthenticatedUser,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> list[ConversationMessageOut]:
    call = await CallService(db, settings).get_call_detail(call_id)
    if not call.session:
        return []
    return [
        ConversationMessageOut.model_validate(m)
        for m in sorted(call.session.messages, key=lambda x: x.sequence_number)
    ]


@router.get("/calls/{call_id}/conversation", response_model=ConversationSessionOut | None)
async def get_call_conversation(
    call_id: uuid.UUID,
    user: AnyAuthenticatedUser,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ConversationSessionOut | None:
    call = await CallService(db, settings).get_call_detail(call_id)
    if not call.session:
        return None
    return ConversationSessionOut.model_validate(call.session)


@router.post("/calls/{call_id}/simulate/turn", response_model=SimulateTurnResponse)
async def simulate_conversation_turn(
    call_id: uuid.UUID,
    payload: SimulateTurnRequest,
    user: OperatorOrAdmin,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SimulateTurnResponse:
    """Interactive Demo Simulator endpoint: advance a simulated call by one guest utterance."""
    call = await CallService(db, settings).get_call_detail(call_id)
    if not call.is_simulated:
        raise ValidationError("Turn simulation is only permitted on simulated demo calls")

    wf = WorkflowService(db, settings)
    updated_call, turn_out = await wf.process_interactive_turn(call_id, payload.guest_utterance)
    return SimulateTurnResponse(
        call_id=updated_call.id,
        call_status=updated_call.status,
        conversation_state=turn_out.next_state.value,
        ai_reply=turn_out.ai_text,
        should_end_call=turn_out.should_end_call,
        outcome=turn_out.outcome,
        feedback=updated_call.feedback,
        whatsapp_message=(
            updated_call.whatsapp_messages[-1] if updated_call.whatsapp_messages else None
        ),
    )


@router.post("/calls/{call_id}/simulate/run", response_model=CallDetailOut)
async def run_simulated_scenario(
    call_id: uuid.UUID,
    user: OperatorOrAdmin,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> CallDetailOut:
    """Execute a simulated call scenario immediately and return the completed call."""
    call = await CallService(db, settings).get_call_detail(call_id)
    if not call.is_simulated:
        raise ValidationError("Scenario execution is only permitted on simulated demo calls")
    wf = WorkflowService(db, settings)
    completed = await wf.execute_outbound_call(call_id)
    return CallDetailOut.model_validate(completed)


@router.post("/guests/{guest_id}/do-not-call")
async def update_guest_dnc(
    guest_id: uuid.UUID,
    payload: DoNotCallUpdate,
    user: OperatorOrAdmin,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    guest = await CallService(db, settings).set_guest_do_not_call(
        guest_id, payload.do_not_call, actor=user
    )
    return {"guest_id": str(guest.id), "do_not_call": guest.do_not_call}
