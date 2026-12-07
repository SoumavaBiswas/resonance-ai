"""Pydantic v2 API request and response schemas."""

from datetime import datetime
import re
from typing import Any, Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator


def normalize_e164(phone: str) -> str:
    cleaned = re.sub(r"[\s\-\(\)]", "", phone.strip())
    if not re.match(r"^\+?[1-9]\d{6,14}$", cleaned):
        raise ValueError("Phone number must be a valid international number (7-15 digits, optional +)")
    return cleaned if cleaned.startswith("+") else f"+{cleaned}"


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------
class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=150)
    password: str = Field(min_length=4, max_length=128)


class UserProfile(BaseModel):
    email: str
    role: str
    name: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserProfile


# ---------------------------------------------------------------------------
# Calls & Conversations
# ---------------------------------------------------------------------------
class CreateCallRequest(BaseModel):
    guest_name: str = Field(min_length=1, max_length=150)
    phone_number: str = Field(min_length=7, max_length=32)
    hotel_name: str | None = Field(default=None, max_length=200)
    preferred_language: str = Field(default="en", max_length=32)
    review_url: str | None = Field(default=None, max_length=512)
    checkout_date: datetime | None = None
    stay_context: str | None = Field(default=None, max_length=1000)
    additional_notes: str | None = Field(default=None, max_length=1000)
    consent_given: bool
    whatsapp_consent: bool = True
    scheduled_at: datetime | None = None
    is_simulated: bool | None = None
    simulation_scenario: str | None = Field(
        default=None,
        description="positive | negative | mixed | busy | no_answer | failed | no_response | end_early | interactive",
    )
    idempotency_key: str | None = Field(default=None, max_length=128)

    @field_validator("guest_name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Guest name cannot be blank")
        return cleaned

    @field_validator("phone_number")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        return normalize_e164(v)


class ConversationMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    speaker: str
    sequence_number: int
    content: str
    state_at_turn: str
    audio_duration_ms: int | None = None
    stt_confidence: float | None = None
    detected_language: str | None = None
    timestamp: datetime


class ConversationSessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    call_id: uuid.UUID
    state: str
    detected_language: str | None = None
    turn_count: int
    ambiguity_count: int
    silence_count: int
    covered_topics: list[str]
    llm_provider: str | None = None
    llm_model: str | None = None
    started_at: datetime
    ended_at: datetime | None = None
    messages: list[ConversationMessageOut] = Field(default_factory=list)


class FeedbackRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    call_id: uuid.UUID
    guest_id: uuid.UUID
    overall_sentiment: str
    satisfaction_score: int
    categories: dict[str, Any]
    complaints: list[str]
    suggestions: list[str]
    positive_comments: list[str]
    summary: str
    confidence: float | None = None
    unresolved_serious_complaint: bool
    review_eligible: bool
    eligibility_reason: str | None = None
    created_at: datetime


class WhatsAppMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    call_id: uuid.UUID
    provider: str
    destination_phone: str
    template_id: str | None = None
    message_content: str
    review_url: str
    gupshup_message_id: str | None = None
    status: str
    retry_count: int
    error_reason: str | None = None
    sent_at: datetime | None = None
    delivered_at: datetime | None = None
    read_at: datetime | None = None
    created_at: datetime


class CallSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    guest_id: uuid.UUID
    guest_name: str
    phone_number: str
    hotel_name: str | None = None
    preferred_language: str
    review_url: str | None = None
    status: str
    is_simulated: bool
    simulation_scenario: str | None = None
    telephony_provider: str
    exotel_call_sid: str | None = None
    duration_seconds: int | None = None
    retry_count: int
    scheduled_at: datetime | None = None
    started_at: datetime | None = None
    ended_at: datetime | None = None
    created_at: datetime
    overall_sentiment: str | None = None
    satisfaction_score: int | None = None
    whatsapp_status: str | None = None


class CallDetailOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    guest_id: uuid.UUID
    guest_name: str
    phone_number: str
    hotel_name: str | None = None
    preferred_language: str
    review_url: str | None = None
    checkout_date: datetime | None = None
    stay_context: str | None = None
    additional_notes: str | None = None
    consent_given: bool
    consent_timestamp: datetime | None = None
    whatsapp_consent: bool
    status: str
    is_simulated: bool
    simulation_scenario: str | None = None
    telephony_provider: str
    exotel_call_sid: str | None = None
    recording_url: str | None = None
    recording_expires_at: datetime | None = None
    scheduled_at: datetime | None = None
    started_at: datetime | None = None
    ended_at: datetime | None = None
    duration_seconds: int | None = None
    retry_count: int
    max_retries: int
    failure_reason: str | None = None
    created_at: datetime
    updated_at: datetime
    session: ConversationSessionOut | None = None
    feedback: FeedbackRecordOut | None = None
    whatsapp_messages: list[WhatsAppMessageOut] = Field(default_factory=list)


class PaginatedCallsOut(BaseModel):
    items: list[CallSummaryOut]
    total: int
    page: int
    page_size: int


class PaginatedFeedbackOut(BaseModel):
    items: list[FeedbackRecordOut]
    total: int
    page: int
    page_size: int


class SimulateTurnRequest(BaseModel):
    guest_utterance: str = Field(default="", max_length=2000)


class SimulateTurnResponse(BaseModel):
    call_id: uuid.UUID
    call_status: str
    conversation_state: str
    ai_reply: str
    should_end_call: bool
    outcome: str
    feedback: FeedbackRecordOut | None = None
    whatsapp_message: WhatsAppMessageOut | None = None


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------
class AnalyticsOverviewOut(BaseModel):
    total_calls: int
    completed_calls: int
    in_progress_calls: int
    failed_calls: int
    positive_feedback: int
    negative_feedback: int
    neutral_feedback: int
    mixed_feedback: int
    average_satisfaction_score: float
    call_completion_rate: float
    average_call_duration_seconds: float
    whatsapp_sent: int
    whatsapp_delivered: int
    whatsapp_failed: int
    whatsapp_delivery_rate: float


class SentimentDistributionItem(BaseModel):
    sentiment: str
    count: int
    percentage: float


class CallTrendPoint(BaseModel):
    date: str
    total_calls: int
    completed_calls: int
    positive_calls: int
    negative_calls: int
    avg_satisfaction: float | None = None


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
class ProviderModelConfig(BaseModel):
    model: str = Field(min_length=1, max_length=100)
    temperature: float = Field(default=0.4, ge=0.0, le=1.5)
    max_tokens: int = Field(default=1024, ge=64, le=8192)


class LLMConfigOut(BaseModel):
    provider: Literal["openai", "gemini", "mistral", "mock"]
    openai: ProviderModelConfig
    gemini: ProviderModelConfig
    mistral: ProviderModelConfig
    mock: ProviderModelConfig
    configured_keys: dict[str, bool]


class LLMConfigUpdate(BaseModel):
    provider: Literal["openai", "gemini", "mistral", "mock"]
    openai: ProviderModelConfig | None = None
    gemini: ProviderModelConfig | None = None
    mistral: ProviderModelConfig | None = None


class IntegrationsConfigOut(BaseModel):
    demo_mode: bool
    telephony_provider: Literal["mock", "exotel"]
    whatsapp_provider: Literal["mock", "gupshup"]
    stt_provider: Literal["mock", "whisper"]
    tts_provider: Literal["mock", "openai"]
    review_eligibility_min_score: int
    default_review_url: str
    recording_retention_days: int
    configured_integrations: dict[str, bool]


class IntegrationsConfigUpdate(BaseModel):
    demo_mode: bool | None = None
    telephony_provider: Literal["mock", "exotel"] | None = None
    whatsapp_provider: Literal["mock", "gupshup"] | None = None
    stt_provider: Literal["mock", "whisper"] | None = None
    tts_provider: Literal["mock", "openai"] | None = None
    review_eligibility_min_score: int | None = Field(default=None, ge=1, le=5)
    default_review_url: str | None = Field(default=None, max_length=512)
    recording_retention_days: int | None = Field(default=None, ge=1, le=365)


class DoNotCallUpdate(BaseModel):
    do_not_call: bool
