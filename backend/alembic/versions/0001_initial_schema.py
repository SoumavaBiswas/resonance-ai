"""Initial schema for AI Feedback Voice Agent.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-06
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _json_type() -> sa.JSON:
    return sa.JSON().with_variant(postgresql.JSONB(astext_type=None), "postgresql")


def upgrade() -> None:
    op.create_table(
        "guests",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("phone_number", sa.String(length=32), nullable=False),
        sa.Column("preferred_language", sa.String(length=32), nullable=False, server_default="en"),
        sa.Column("do_not_call", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("whatsapp_opt_in", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("last_hotel_name", sa.String(length=200), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_guests_phone_number", "guests", ["phone_number"], unique=True)

    op.create_table(
        "calls",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "guest_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("guests.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True, unique=True),
        sa.Column("guest_name", sa.String(length=150), nullable=False),
        sa.Column("phone_number", sa.String(length=32), nullable=False),
        sa.Column("hotel_name", sa.String(length=200), nullable=True),
        sa.Column("preferred_language", sa.String(length=32), nullable=False, server_default="en"),
        sa.Column("review_url", sa.String(length=512), nullable=True),
        sa.Column("checkout_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("stay_context", sa.Text(), nullable=True),
        sa.Column("additional_notes", sa.Text(), nullable=True),
        sa.Column("consent_given", sa.Boolean(), nullable=False),
        sa.Column("consent_timestamp", sa.DateTime(timezone=True), nullable=True),
        sa.Column("whatsapp_consent", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="CREATED"),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("simulation_scenario", sa.String(length=64), nullable=True),
        sa.Column("telephony_provider", sa.String(length=32), nullable=False, server_default="mock"),
        sa.Column("exotel_call_sid", sa.String(length=128), nullable=True, unique=True),
        sa.Column("recording_url", sa.String(length=512), nullable=True),
        sa.Column("recording_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_seconds", sa.Integer(), nullable=True),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_retries", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column("metadata_json", _json_type(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_calls_guest_id", "calls", ["guest_id"])
    op.create_index("ix_calls_phone_number", "calls", ["phone_number"])
    op.create_index("ix_calls_hotel_name", "calls", ["hotel_name"])
    op.create_index("ix_calls_status", "calls", ["status"])
    op.create_index("ix_calls_is_simulated", "calls", ["is_simulated"])
    op.create_index("ix_calls_exotel_call_sid", "calls", ["exotel_call_sid"], unique=True)
    op.create_index("ix_calls_scheduled_at", "calls", ["scheduled_at"])
    op.create_index("ix_calls_created_at", "calls", ["created_at"])
    op.create_index("ix_calls_status_created_at", "calls", ["status", "created_at"])
    op.create_index("ix_calls_hotel_created_at", "calls", ["hotel_name", "created_at"])

    op.create_table(
        "conversation_sessions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "call_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("calls.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("state", sa.String(length=32), nullable=False, server_default="INITIATED"),
        sa.Column("detected_language", sa.String(length=32), nullable=True),
        sa.Column("turn_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("ambiguity_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("silence_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("covered_topics", _json_type(), nullable=False),
        sa.Column("context_summary", sa.Text(), nullable=True),
        sa.Column("llm_provider", sa.String(length=32), nullable=True),
        sa.Column("llm_model", sa.String(length=64), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_conversation_sessions_call_id", "conversation_sessions", ["call_id"], unique=True)
    op.create_index("ix_conversation_sessions_state", "conversation_sessions", ["state"])

    op.create_table(
        "conversation_messages",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "session_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("conversation_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "call_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("calls.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("speaker", sa.String(length=16), nullable=False),
        sa.Column("sequence_number", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("state_at_turn", sa.String(length=32), nullable=False),
        sa.Column("audio_duration_ms", sa.Integer(), nullable=True),
        sa.Column("stt_confidence", sa.Float(), nullable=True),
        sa.Column("detected_language", sa.String(length=32), nullable=True),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("session_id", "sequence_number", name="uq_session_sequence"),
    )
    op.create_index("ix_conversation_messages_session_id", "conversation_messages", ["session_id"])
    op.create_index("ix_conversation_messages_call_id", "conversation_messages", ["call_id"])

    op.create_table(
        "feedback_records",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "call_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("calls.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "guest_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("guests.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("overall_sentiment", sa.String(length=24), nullable=False),
        sa.Column("satisfaction_score", sa.Integer(), nullable=False),
        sa.Column("categories", _json_type(), nullable=False),
        sa.Column("complaints", _json_type(), nullable=False),
        sa.Column("suggestions", _json_type(), nullable=False),
        sa.Column("positive_comments", _json_type(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column(
            "unresolved_serious_complaint",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column("review_eligible", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("eligibility_reason", sa.Text(), nullable=True),
        sa.Column("raw_llm_output", _json_type(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_feedback_records_call_id", "feedback_records", ["call_id"], unique=True)
    op.create_index("ix_feedback_records_guest_id", "feedback_records", ["guest_id"])
    op.create_index("ix_feedback_records_overall_sentiment", "feedback_records", ["overall_sentiment"])
    op.create_index("ix_feedback_records_satisfaction_score", "feedback_records", ["satisfaction_score"])
    op.create_index("ix_feedback_records_review_eligible", "feedback_records", ["review_eligible"])
    op.create_index("ix_feedback_records_created_at", "feedback_records", ["created_at"])

    op.create_table(
        "whatsapp_messages",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "call_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("calls.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "guest_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("guests.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "feedback_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("feedback_records.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False, unique=True),
        sa.Column("provider", sa.String(length=32), nullable=False, server_default="mock"),
        sa.Column("destination_phone", sa.String(length=32), nullable=False),
        sa.Column("template_id", sa.String(length=128), nullable=True),
        sa.Column("message_content", sa.Text(), nullable=False),
        sa.Column("review_url", sa.String(length=512), nullable=False),
        sa.Column("gupshup_message_id", sa.String(length=128), nullable=True, unique=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="PENDING"),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_reason", sa.Text(), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_whatsapp_messages_call_id", "whatsapp_messages", ["call_id"])
    op.create_index("ix_whatsapp_messages_guest_id", "whatsapp_messages", ["guest_id"])
    op.create_index("ix_whatsapp_messages_destination_phone", "whatsapp_messages", ["destination_phone"])
    op.create_index(
        "ix_whatsapp_messages_gupshup_message_id",
        "whatsapp_messages",
        ["gupshup_message_id"],
        unique=True,
    )
    op.create_index("ix_whatsapp_messages_status", "whatsapp_messages", ["status"])

    op.create_table(
        "integration_events",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("external_event_id", sa.String(length=160), nullable=False),
        sa.Column(
            "call_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("calls.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("payload", _json_type(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="RECEIVED"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("provider", "external_event_id", name="uq_provider_external_event"),
    )
    op.create_index("ix_integration_events_provider", "integration_events", ["provider"])
    op.create_index("ix_integration_events_event_type", "integration_events", ["event_type"])
    op.create_index("ix_integration_events_call_id", "integration_events", ["call_id"])

    op.create_table(
        "outbox_events",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("aggregate_type", sa.String(length=64), nullable=False),
        sa.Column("aggregate_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False, unique=True),
        sa.Column("payload", _json_type(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="PENDING"),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_retries", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_outbox_events_aggregate_type", "outbox_events", ["aggregate_type"])
    op.create_index("ix_outbox_events_aggregate_id", "outbox_events", ["aggregate_id"])
    op.create_index("ix_outbox_events_event_type", "outbox_events", ["event_type"])
    op.create_index("ix_outbox_events_status", "outbox_events", ["status"])
    op.create_index(
        "ix_outbox_status_next_attempt", "outbox_events", ["status", "next_attempt_at"]
    )

    op.create_table(
        "llm_usage_logs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "call_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("calls.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("model", sa.String(length=64), nullable=False),
        sa.Column("operation", sa.String(length=64), nullable=False),
        sa.Column("prompt_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completion_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("latency_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("success", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_llm_usage_logs_call_id", "llm_usage_logs", ["call_id"])
    op.create_index("ix_llm_usage_logs_provider", "llm_usage_logs", ["provider"])
    op.create_index("ix_llm_usage_logs_created_at", "llm_usage_logs", ["created_at"])

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("actor_email", sa.String(length=150), nullable=False),
        sa.Column("actor_role", sa.String(length=32), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("resource_type", sa.String(length=64), nullable=False),
        sa.Column("resource_id", sa.String(length=128), nullable=True),
        sa.Column("details", _json_type(), nullable=False),
        sa.Column("correlation_id", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audit_logs_actor_email", "audit_logs", ["actor_email"])
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"])
    op.create_index("ix_audit_logs_resource_type", "audit_logs", ["resource_type"])
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"])

    op.create_table(
        "system_configs",
        sa.Column("key", sa.String(length=64), primary_key=True),
        sa.Column("value", _json_type(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("system_configs")
    op.drop_table("audit_logs")
    op.drop_table("llm_usage_logs")
    op.drop_table("outbox_events")
    op.drop_table("integration_events")
    op.drop_table("whatsapp_messages")
    op.drop_table("feedback_records")
    op.drop_table("conversation_messages")
    op.drop_table("conversation_sessions")
    op.drop_table("calls")
    op.drop_table("guests")
