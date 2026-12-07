"""Mock Gupshup WhatsApp adapter for Demo Mode and automated testing."""

from typing import Any
import uuid

from app.integrations.whatsapp.base import (
    BaseWhatsAppAdapter,
    WhatsAppDeliveryEvent,
    WhatsAppSendRequest,
    WhatsAppSendResult,
)
from app.integrations.whatsapp.gupshup import GUPSHUP_STATUS_MAP
from app.models.enums import WhatsAppStatus


class MockGupshupAdapter(BaseWhatsAppAdapter):
    """Simulates Gupshup WhatsApp delivery without calling external APIs."""

    provider_name = "mock"

    async def send_review_message(self, request: WhatsAppSendRequest) -> WhatsAppSendResult:
        return WhatsAppSendResult(
            external_message_id=f"mock_gs_{uuid.uuid4().hex[:16]}",
            status=WhatsAppStatus.DELIVERED,
            provider="mock",
            raw_response={
                "status": "submitted",
                "simulated": True,
                "destination": request.destination_phone,
            },
        )

    def parse_delivery_webhook(self, payload: dict[str, Any]) -> WhatsAppDeliveryEvent | None:
        inner = payload.get("payload") or payload
        gs_id = inner.get("gsId") or inner.get("messageId")
        if not gs_id:
            return None
        raw_type = str(inner.get("type") or inner.get("status") or "delivered").lower()
        mapped = GUPSHUP_STATUS_MAP.get(raw_type, WhatsAppStatus.DELIVERED)
        return WhatsAppDeliveryEvent(
            external_message_id=str(gs_id),
            status=mapped,
            raw_event_type=raw_type,
            reason=inner.get("reason"),
        )
