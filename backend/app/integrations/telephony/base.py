"""Telephony adapter interface and normalized data types."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from app.models.enums import CallStatus


@dataclass(frozen=True)
class OutboundCallRequest:
    call_id: str
    to_phone: str
    guest_name: str
    hotel_name: str | None = None
    preferred_language: str = "en"
    scenario: str | None = None


@dataclass(frozen=True)
class OutboundCallResult:
    external_call_id: str
    status: CallStatus
    provider: str
    raw_response: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class TelephonyStatusEvent:
    external_call_id: str
    call_id: str | None
    status: CallStatus
    duration_seconds: int | None = None
    recording_url: str | None = None
    raw_status: str = ""
    failure_reason: str | None = None


class BaseTelephonyAdapter(ABC):
    """Provider-independent outbound telephony abstraction."""

    provider_name: str = "base"

    @abstractmethod
    async def initiate_call(self, request: OutboundCallRequest) -> OutboundCallResult:
        """Initiate an outbound voice call."""

    @abstractmethod
    async def cancel_call(self, external_call_id: str) -> bool:
        """Attempt to cancel an in-flight outbound call."""

    @abstractmethod
    def parse_status_webhook(self, payload: dict[str, Any]) -> TelephonyStatusEvent:
        """Normalize an inbound telephony status callback payload."""
