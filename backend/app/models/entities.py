"""SQLAlchemy ORM models for all core tables."""

from datetime import datetime
import uuid

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, utc_now
from app.models.enums import (
    CallStatus,
    ConversationState,
    IntegrationEventStatus,
    OutboxStatus,
    WhatsAppStatus,
)
from app.models.types import JSONBType


class Guest(Base):
    """Lightweight reusable guest record for consent, DNC, and call association."""

    __tablename__ = "guests"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    phone_number: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    preferred_language: Mapped[str] = mapped_column(String(32), default="en", nullable=False)
    do_not_call: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    whatsapp_opt_in: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_hotel_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    calls: Mapped[list["Call"]] = relationship(back_populates="guest", cascade="all, delete-orphan")


class Call(Base):
    """Outbound AI feedback call record and lifecycle state."""

    __tablename__ = "calls"
    __table_args__ = (
        Index("ix_calls_status_created_at", "status", "created_at"),
        Index("ix_calls_hotel_created_at", "hotel_name", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    guest_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("guests.id", ondelete="CASCADE"), index=True, nullable=False
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True)
    guest_name: Mapped[str] = mapped_column(String(150), nullable=False)
    phone_number: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    hotel_name: Mapped[str | None] = mapped_column(String(200), index=True, nullable=True)
    preferred_language: Mapped[str] = mapped_column(String(32), default="en", nullable=False)
    review_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    checkout_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    stay_context: Mapped[str | None] = mapped_column(Text, nullable=True)
    additional_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    consent_given: Mapped[bool] = mapped_column(Boolean, nullable=False)
    consent_timestamp: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    whatsapp_consent: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    status: Mapped[str] = mapped_column(
        String(32), default=CallStatus.CREATED.value, index=True, nullable=False
    )
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    simulation_scenario: Mapped[str | None] = mapped_column(String(64), nullable=True)
    telephony_provider: Mapped[str] = mapped_column(String(32), default="mock", nullable=False)
    exotel_call_sid: Mapped[str | None] = mapped_column(
        String(128), unique=True, index=True, nullable=True
    )
    recording_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    recording_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    scheduled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), index=True, nullable=True
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)

    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_retries: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    guest: Mapped["Guest"] = relationship(back_populates="calls")
    session: Mapped["ConversationSession | None"] = relationship(
        back_populates="call", uselist=False, cascade="all, delete-orphan"
    )
    feedback: Mapped["FeedbackRecord | None"] = relationship(
        back_populates="call", uselist=False, cascade="all, delete-orphan"
    )
    whatsapp_messages: Mapped[list["WhatsAppMessage"]] = relationship(
        back_populates="call", cascade="all, delete-orphan"
    )


class ConversationSession(Base):
    """Per-call AI conversation state machine session."""

    __tablename__ = "conversation_sessions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    call_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("calls.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    state: Mapped[str] = mapped_column(
        String(32), default=ConversationState.INITIATED.value, index=True, nullable=False
    )
    detected_language: Mapped[str | None] = mapped_column(String(32), nullable=True)
    turn_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    ambiguity_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    silence_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    covered_topics: Mapped[list] = mapped_column(JSONBType, default=list, nullable=False)
    context_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    llm_provider: Mapped[str | None] = mapped_column(String(32), nullable=True)
    llm_model: Mapped[str | None] = mapped_column(String(64), nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    call: Mapped["Call"] = relationship(back_populates="session")
    messages: Mapped[list["ConversationMessage"]] = relationship(
        back_populates="session",
        order_by="ConversationMessage.sequence_number",
        cascade="all, delete-orphan",
    )


class ConversationMessage(Base):
    """Individual utterance in a conversation transcript."""

    __tablename__ = "conversation_messages"
    __table_args__ = (
        UniqueConstraint("session_id", "sequence_number", name="uq_session_sequence"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("conversation_sessions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    call_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("calls.id", ondelete="CASCADE"), index=True, nullable=False
    )
    speaker: Mapped[str] = mapped_column(String(16), nullable=False)  # ai | guest | system
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    state_at_turn: Mapped[str] = mapped_column(String(32), nullable=False)
    audio_duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    stt_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    detected_language: Mapped[str | None] = mapped_column(String(32), nullable=True)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    session: Mapped["ConversationSession"] = relationship(back_populates="messages")


class FeedbackRecord(Base):
    """Structured AI-extracted feedback and deterministic review eligibility."""

    __tablename__ = "feedback_records"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    call_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("calls.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    guest_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("guests.id", ondelete="CASCADE"), index=True, nullable=False
    )
    overall_sentiment: Mapped[str] = mapped_column(String(24), index=True, nullable=False)
    satisfaction_score: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    categories: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)
    complaints: Mapped[list] = mapped_column(JSONBType, default=list, nullable=False)
    suggestions: Mapped[list] = mapped_column(JSONBType, default=list, nullable=False)
    positive_comments: Mapped[list] = mapped_column(JSONBType, default=list, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    unresolved_serious_complaint: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    review_eligible: Mapped[bool] = mapped_column(
        Boolean, default=False, index=True, nullable=False
    )
    eligibility_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_llm_output: Mapped[dict | None] = mapped_column(JSONBType, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    call: Mapped["Call"] = relationship(back_populates="feedback")


class WhatsAppMessage(Base):
    """WhatsApp review-link message log and delivery tracking."""

    __tablename__ = "whatsapp_messages"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    call_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("calls.id", ondelete="CASCADE"), index=True, nullable=False
    )
    guest_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("guests.id", ondelete="CASCADE"), index=True, nullable=False
    )
    feedback_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("feedback_records.id", ondelete="SET NULL"), nullable=True
    )
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    provider: Mapped[str] = mapped_column(String(32), default="mock", nullable=False)
    destination_phone: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    template_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    message_content: Mapped[str] = mapped_column(Text, nullable=False)
    review_url: Mapped[str] = mapped_column(String(512), nullable=False)
    gupshup_message_id: Mapped[str | None] = mapped_column(
        String(128), unique=True, index=True, nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(32), default=WhatsAppStatus.PENDING.value, index=True, nullable=False
    )
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    call: Mapped["Call"] = relationship(back_populates="whatsapp_messages")


class IntegrationEvent(Base):
    """Inbound webhook events from Exotel and Gupshup for idempotency & audit."""

    __tablename__ = "integration_events"
    __table_args__ = (
        UniqueConstraint("provider", "external_event_id", name="uq_provider_external_event"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    provider: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    external_event_id: Mapped[str] = mapped_column(String(160), nullable=False)
    call_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("calls.id", ondelete="SET NULL"), index=True, nullable=True
    )
    payload: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default=IntegrationEventStatus.RECEIVED.value, nullable=False
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class OutboxEvent(Base):
    """Transactional outbox table guaranteeing reliable async task dispatch."""

    __tablename__ = "outbox_events"
    __table_args__ = (Index("ix_outbox_status_next_attempt", "status", "next_attempt_at"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    aggregate_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    aggregate_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    payload: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default=OutboxStatus.PENDING.value, index=True, nullable=False
    )
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_retries: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    next_attempt_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class LLMUsageLog(Base):
    """Token usage, latency, and reliability telemetry per LLM invocation."""

    __tablename__ = "llm_usage_logs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    call_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("calls.id", ondelete="SET NULL"), index=True, nullable=True
    )
    provider: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    model: Mapped[str] = mapped_column(String(64), nullable=False)
    operation: Mapped[str] = mapped_column(String(64), nullable=False)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    success: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True, nullable=False
    )


class AuditLog(Base):
    """Security and administrative audit trail."""

    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    actor_email: Mapped[str] = mapped_column(String(150), index=True, nullable=False)
    actor_role: Mapped[str] = mapped_column(String(32), nullable=False)
    action: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    resource_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    details: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)
    correlation_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True, nullable=False
    )


class SystemConfig(Base):
    """Persistent runtime configuration overrides (LLM & Integration settings)."""

    __tablename__ = "system_configs"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )
