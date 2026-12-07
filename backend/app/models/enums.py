"""Domain status enums and constants."""

from enum import StrEnum


class CallStatus(StrEnum):
    CREATED = "CREATED"
    SCHEDULED = "SCHEDULED"
    INITIATING = "INITIATING"
    RINGING = "RINGING"
    ANSWERED = "ANSWERED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    BUSY = "BUSY"
    NO_ANSWER = "NO_ANSWER"
    CANCELLED = "CANCELLED"


ACTIVE_CALL_STATUSES = {
    CallStatus.CREATED,
    CallStatus.SCHEDULED,
    CallStatus.INITIATING,
    CallStatus.RINGING,
    CallStatus.ANSWERED,
    CallStatus.IN_PROGRESS,
}

TERMINAL_CALL_STATUSES = {
    CallStatus.COMPLETED,
    CallStatus.FAILED,
    CallStatus.BUSY,
    CallStatus.NO_ANSWER,
    CallStatus.CANCELLED,
}


class ConversationState(StrEnum):
    INITIATED = "INITIATED"
    GREETING = "GREETING"
    CONSENT_CHECK = "CONSENT_CHECK"
    OVERALL_FEEDBACK = "OVERALL_FEEDBACK"
    FOLLOW_UP = "FOLLOW_UP"
    CLOSING = "CLOSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class SentimentLabel(StrEnum):
    POSITIVE = "positive"
    NEUTRAL = "neutral"
    NEGATIVE = "negative"
    MIXED = "mixed"


class WhatsAppStatus(StrEnum):
    PENDING = "PENDING"
    ENQUEUED = "ENQUEUED"
    SENT = "SENT"
    DELIVERED = "DELIVERED"
    READ = "READ"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"


class OutboxStatus(StrEnum):
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    PROCESSED = "PROCESSED"
    FAILED = "FAILED"
    DEAD_LETTER = "DEAD_LETTER"


class IntegrationEventStatus(StrEnum):
    RECEIVED = "RECEIVED"
    PROCESSED = "PROCESSED"
    IGNORED = "IGNORED"
    FAILED = "FAILED"
