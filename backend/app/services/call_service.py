"""Call Management Service: validation, consent, idempotency, DNC, and lifecycle control."""

from datetime import UTC, datetime, timedelta
import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import Settings, get_settings
from app.core.database import utc_now
from app.core.exceptions import (
    ConflictError,
    ConsentRequiredError,
    DoNotCallError,
    NotFoundError,
    ValidationError,
)
from app.core.logging import correlation_id_ctx, get_logger
from app.core.security import AuthenticatedUser
from app.models.entities import (
    AuditLog,
    Call,
    ConversationSession,
    FeedbackRecord,
    Guest,
    OutboxEvent,
)
from app.models.enums import (
    ACTIVE_CALL_STATUSES,
    CallStatus,
    ConversationState,
    OutboxStatus,
)
from app.schemas import CallSummaryOut, CreateCallRequest, PaginatedCallsOut
from app.services.config_service import get_integrations_config_dict

logger = get_logger(__name__)


class CallService:
    """Manages call creation, lifecycle transitions, retries, and cancellations."""

    def __init__(self, db: AsyncSession, settings: Settings | None = None) -> None:
        self.db = db
        self.settings = settings or get_settings()

    async def create_call(
        self,
        payload: CreateCallRequest,
        *,
        actor: AuthenticatedUser,
        header_idempotency_key: str | None = None,
    ) -> tuple[Call, OutboxEvent | None, bool]:
        """Create a call + session + outbox event atomically. Returns (call, outbox, was_replayed)."""
        idem_key = header_idempotency_key or payload.idempotency_key
        if idem_key:
            existing = (
                await self.db.execute(
                    select(Call)
                    .options(
                        selectinload(Call.session).selectinload(ConversationSession.messages),
                        selectinload(Call.feedback),
                        selectinload(Call.whatsapp_messages),
                    )
                    .where(Call.idempotency_key == idem_key)
                )
            ).scalar_one_or_none()
            if existing is not None:
                return existing, None, True

        if not payload.consent_given:
            raise ConsentRequiredError(
                "Guest communication consent is required before initiating an outbound call"
            )

        guest = (
            await self.db.execute(
                select(Guest).where(Guest.phone_number == payload.phone_number)
            )
        ).scalar_one_or_none()

        if guest is not None and guest.do_not_call:
            raise DoNotCallError(
                "Cannot initiate call: this phone number is marked Do-Not-Call"
            )

        active_status_values = [s.value for s in ACTIVE_CALL_STATUSES]
        active_existing = (
            await self.db.execute(
                select(Call).where(
                    Call.phone_number == payload.phone_number,
                    Call.status.in_(active_status_values),
                )
            )
        ).scalar_one_or_none()
        if active_existing is not None:
            raise ConflictError(
                "An active feedback call is already in progress or scheduled for this phone number",
                details={"existing_call_id": str(active_existing.id)},
            )

        integrations_cfg = await get_integrations_config_dict(self.db, self.settings)
        demo_mode = bool(integrations_cfg.get("demo_mode", self.settings.demo_mode))
        telephony_provider = str(
            integrations_cfg.get("telephony_provider", self.settings.telephony_provider)
        )
        is_simulated = (
            payload.is_simulated
            if payload.is_simulated is not None
            else (demo_mode or telephony_provider == "mock")
        )
        effective_provider = "mock" if is_simulated else telephony_provider

        now = utc_now()
        if guest is None:
            guest = Guest(
                name=payload.guest_name,
                phone_number=payload.phone_number,
                preferred_language=payload.preferred_language,
                whatsapp_opt_in=payload.whatsapp_consent,
                last_hotel_name=payload.hotel_name,
                notes=payload.additional_notes,
            )
            self.db.add(guest)
            await self.db.flush()
        else:
            guest.name = payload.guest_name
            guest.preferred_language = payload.preferred_language
            if payload.hotel_name:
                guest.last_hotel_name = payload.hotel_name

        is_future_scheduled = bool(
            payload.scheduled_at and payload.scheduled_at > now + timedelta(seconds=5)
        )
        initial_status = (
            CallStatus.SCHEDULED.value if is_future_scheduled else CallStatus.CREATED.value
        )

        review_url = payload.review_url or str(
            integrations_cfg.get("default_review_url", self.settings.default_review_url)
        )
        retention_days = int(
            integrations_cfg.get(
                "recording_retention_days", self.settings.recording_retention_days
            )
        )

        call = Call(
            guest_id=guest.id,
            idempotency_key=idem_key,
            guest_name=payload.guest_name,
            phone_number=payload.phone_number,
            hotel_name=payload.hotel_name,
            preferred_language=payload.preferred_language,
            review_url=review_url,
            checkout_date=payload.checkout_date,
            stay_context=payload.stay_context,
            additional_notes=payload.additional_notes,
            consent_given=True,
            consent_timestamp=now,
            whatsapp_consent=payload.whatsapp_consent,
            status=initial_status,
            is_simulated=is_simulated,
            simulation_scenario=payload.simulation_scenario
            or ("positive" if is_simulated else None),
            telephony_provider=effective_provider,
            scheduled_at=payload.scheduled_at,
            max_retries=self.settings.max_call_retries,
            recording_expires_at=now + timedelta(days=retention_days),
        )
        self.db.add(call)
        await self.db.flush()

        session_row = ConversationSession(
            call_id=call.id,
            state=ConversationState.INITIATED.value,
        )
        self.db.add(session_row)

        outbox = OutboxEvent(
            aggregate_type="call",
            aggregate_id=call.id,
            event_type="call.initiate",
            idempotency_key=f"call_initiate:{call.id}:0",
            payload={"call_id": str(call.id)},
            status=OutboxStatus.PENDING.value,
            next_attempt_at=payload.scheduled_at or now,
        )
        self.db.add(outbox)

        self.db.add(
            AuditLog(
                actor_email=actor.email,
                actor_role=actor.role,
                action="CALL_CREATED",
                resource_type="call",
                resource_id=str(call.id),
                details={
                    "is_simulated": is_simulated,
                    "hotel_name": payload.hotel_name,
                    "phone_number": payload.phone_number,
                },
                correlation_id=correlation_id_ctx.get(),
            )
        )

        await self.db.commit()
        logger.info(
            "call_created",
            call_id=str(call.id),
            phone_number=payload.phone_number,
            is_simulated=is_simulated,
            status=initial_status,
        )
        loaded = await self.get_call_detail(call.id)
        return loaded, outbox, False

    async def get_call_detail(self, call_id: uuid.UUID) -> Call:
        stmt = (
            select(Call)
            .options(
                selectinload(Call.session).selectinload(ConversationSession.messages),
                selectinload(Call.feedback),
                selectinload(Call.whatsapp_messages),
            )
            .where(Call.id == call_id)
        )
        call = (await self.db.execute(stmt)).scalar_one_or_none()
        if call is None:
            raise NotFoundError(f"Call {call_id} not found")
        return call

    async def list_calls(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
        status: str | None = None,
        sentiment: str | None = None,
        hotel_name: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        is_simulated: bool | None = None,
    ) -> PaginatedCallsOut:
        stmt = (
            select(Call)
            .options(
                selectinload(Call.feedback),
                selectinload(Call.whatsapp_messages),
            )
        )
        count_stmt = select(func.count(Call.id))

        filters = []
        if search:
            term = f"%{search.strip()}%"
            filters.append(
                or_(
                    Call.guest_name.ilike(term),
                    Call.phone_number.ilike(term),
                    Call.hotel_name.ilike(term),
                )
            )
        if status:
            filters.append(Call.status == status)
        if hotel_name:
            filters.append(Call.hotel_name.ilike(f"%{hotel_name.strip()}%"))
        if date_from:
            filters.append(Call.created_at >= date_from)
        if date_to:
            filters.append(Call.created_at <= date_to)
        if is_simulated is not None:
            filters.append(Call.is_simulated == is_simulated)
        if sentiment:
            stmt = stmt.join(FeedbackRecord, FeedbackRecord.call_id == Call.id)
            count_stmt = count_stmt.join(FeedbackRecord, FeedbackRecord.call_id == Call.id)
            filters.append(FeedbackRecord.overall_sentiment == sentiment)

        if filters:
            stmt = stmt.where(*filters)
            count_stmt = count_stmt.where(*filters)

        total = int((await self.db.execute(count_stmt)).scalar_one() or 0)
        stmt = (
            stmt.order_by(Call.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = (await self.db.execute(stmt)).scalars().all()

        items = [
            CallSummaryOut(
                id=c.id,
                guest_id=c.guest_id,
                guest_name=c.guest_name,
                phone_number=c.phone_number,
                hotel_name=c.hotel_name,
                preferred_language=c.preferred_language,
                review_url=c.review_url,
                status=c.status,
                is_simulated=c.is_simulated,
                simulation_scenario=c.simulation_scenario,
                telephony_provider=c.telephony_provider,
                exotel_call_sid=c.exotel_call_sid,
                duration_seconds=c.duration_seconds,
                retry_count=c.retry_count,
                scheduled_at=c.scheduled_at,
                started_at=c.started_at,
                ended_at=c.ended_at,
                created_at=c.created_at,
                overall_sentiment=c.feedback.overall_sentiment if c.feedback else None,
                satisfaction_score=c.feedback.satisfaction_score if c.feedback else None,
                whatsapp_status=(
                    c.whatsapp_messages[-1].status if c.whatsapp_messages else None
                ),
            )
            for c in rows
        ]
        return PaginatedCallsOut(items=items, total=total, page=page, page_size=page_size)

    async def retry_call(
        self, call_id: uuid.UUID, *, actor: AuthenticatedUser
    ) -> tuple[Call, OutboxEvent]:
        call = await self.get_call_detail(call_id)
        retryable = {
            CallStatus.FAILED.value,
            CallStatus.BUSY.value,
            CallStatus.NO_ANSWER.value,
            CallStatus.CANCELLED.value,
        }
        if call.status not in retryable:
            raise ValidationError(
                f"Cannot retry call in status '{call.status}'"
            )
        if call.retry_count >= call.max_retries:
            raise ValidationError(
                f"Maximum retry attempts ({call.max_retries}) reached for this call"
            )

        guest = await self.db.get(Guest, call.guest_id)
        if guest and guest.do_not_call:
            raise DoNotCallError("Guest is marked Do-Not-Call")

        call.retry_count += 1
        call.status = CallStatus.CREATED.value
        call.failure_reason = None
        call.ended_at = None

        if call.session:
            call.session.state = ConversationState.INITIATED.value
            call.session.ended_at = None
            call.session.silence_count = 0
            call.session.ambiguity_count = 0

        outbox = OutboxEvent(
            aggregate_type="call",
            aggregate_id=call.id,
            event_type="call.initiate",
            idempotency_key=f"call_initiate:{call.id}:{call.retry_count}",
            payload={"call_id": str(call.id), "retry_attempt": call.retry_count},
            status=OutboxStatus.PENDING.value,
            next_attempt_at=utc_now(),
        )
        self.db.add(outbox)
        self.db.add(
            AuditLog(
                actor_email=actor.email,
                actor_role=actor.role,
                action="CALL_RETRIED",
                resource_type="call",
                resource_id=str(call.id),
                details={"retry_count": call.retry_count},
                correlation_id=correlation_id_ctx.get(),
            )
        )
        await self.db.commit()
        return await self.get_call_detail(call.id), outbox

    async def cancel_call(
        self, call_id: uuid.UUID, *, actor: AuthenticatedUser
    ) -> Call:
        call = await self.get_call_detail(call_id)
        if call.status not in {s.value for s in ACTIVE_CALL_STATUSES}:
            raise ValidationError(f"Cannot cancel call in terminal status '{call.status}'")

        call.status = CallStatus.CANCELLED.value
        call.ended_at = utc_now()
        call.failure_reason = f"Cancelled by {actor.email}"
        if call.session and call.session.state not in {
            ConversationState.COMPLETED.value,
            ConversationState.FAILED.value,
        }:
            call.session.state = ConversationState.FAILED.value
            call.session.ended_at = utc_now()

        self.db.add(
            AuditLog(
                actor_email=actor.email,
                actor_role=actor.role,
                action="CALL_CANCELLED",
                resource_type="call",
                resource_id=str(call.id),
                details={"previous_status": call.status},
                correlation_id=correlation_id_ctx.get(),
            )
        )
        await self.db.commit()
        return await self.get_call_detail(call.id)

    async def set_guest_do_not_call(
        self, guest_id: uuid.UUID, do_not_call: bool, *, actor: AuthenticatedUser
    ) -> Guest:
        guest = await self.db.get(Guest, guest_id)
        if guest is None:
            raise NotFoundError(f"Guest {guest_id} not found")
        guest.do_not_call = do_not_call
        self.db.add(
            AuditLog(
                actor_email=actor.email,
                actor_role=actor.role,
                action="GUEST_DNC_UPDATED",
                resource_type="guest",
                resource_id=str(guest.id),
                details={"do_not_call": do_not_call},
                correlation_id=correlation_id_ctx.get(),
            )
        )
        await self.db.commit()
        await self.db.refresh(guest)
        return guest
