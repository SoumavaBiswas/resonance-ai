"""WhatsApp messaging adapter interface and normalized types."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from app.models.enums import WhatsAppStatus


@dataclass(frozen=True)
class WhatsAppSendRequest:
    destination_phone: str
    guest_name: str
    review_url: str
    message_content: str
    template_id: str | None = None
    idempotency_key: str = ""


@dataclass(frozen=True)
class WhatsAppSendResult:
    external_message_id: str
    status: WhatsAppStatus
    provider: str
    raw_response: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class WhatsAppDeliveryEvent:
    external_message_id: str
    status: WhatsAppStatus
    raw_event_type: str
    reason: str | None = None


def format_review_message(review_url: str) -> str:
    """Format the standard post-stay WhatsApp review message."""
    return (
        "Thank you for staying with us! We're glad you had a pleasant experience. "
        f"We'd appreciate it if you could share your experience here: {review_url}"
    )


class BaseWhatsAppAdapter(ABC):
    """Provider-independent WhatsApp messaging abstraction."""

    provider_name: str = "base"

    @abstractmethod
    async def send_review_message(self, request: WhatsAppSendRequest) -> WhatsAppSendResult:
        """Send an automated WhatsApp review request message."""

    @abstractmethod
    def parse_delivery_webhook(self, payload: dict[str, Any]) -> WhatsAppDeliveryEvent | None:
        """Parse an inbound delivery status callback into a normalized event."""
