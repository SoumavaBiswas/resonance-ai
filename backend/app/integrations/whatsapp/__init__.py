"""WhatsApp adapters and factory."""

from app.core.config import Settings, get_settings
from app.integrations.whatsapp.base import (
    BaseWhatsAppAdapter,
    WhatsAppDeliveryEvent,
    WhatsAppSendRequest,
    WhatsAppSendResult,
    format_review_message,
)
from app.integrations.whatsapp.gupshup import GupshupAdapter
from app.integrations.whatsapp.mock_gupshup import MockGupshupAdapter


def build_whatsapp_adapter(
    settings: Settings | None = None,
    *,
    provider_override: str | None = None,
    force_mock: bool = False,
) -> BaseWhatsAppAdapter:
    if force_mock:
        return MockGupshupAdapter()
    cfg = settings or get_settings()
    selected = provider_override or cfg.whatsapp_provider
    if selected == "gupshup" and (cfg.is_gupshup_configured or not cfg.demo_mode):
        return GupshupAdapter(cfg)
    return MockGupshupAdapter()


__all__ = [
    "BaseWhatsAppAdapter",
    "GupshupAdapter",
    "MockGupshupAdapter",
    "WhatsAppDeliveryEvent",
    "WhatsAppSendRequest",
    "WhatsAppSendResult",
    "build_whatsapp_adapter",
    "format_review_message",
]
