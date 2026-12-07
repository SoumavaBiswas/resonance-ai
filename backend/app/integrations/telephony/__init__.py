"""Telephony adapters and factory."""

from app.core.config import Settings, get_settings
from app.integrations.telephony.base import (
    BaseTelephonyAdapter,
    OutboundCallRequest,
    OutboundCallResult,
    TelephonyStatusEvent,
)
from app.integrations.telephony.exotel import ExotelAdapter
from app.integrations.telephony.mock_exotel import DEMO_SCENARIO_SCRIPTS, MockExotelAdapter


def build_telephony_adapter(
    settings: Settings | None = None,
    *,
    provider_override: str | None = None,
    force_mock: bool = False,
) -> BaseTelephonyAdapter:
    if force_mock:
        return MockExotelAdapter()
    cfg = settings or get_settings()
    selected = provider_override or cfg.telephony_provider
    if selected == "exotel" and (cfg.is_exotel_configured or not cfg.demo_mode):
        return ExotelAdapter(cfg)
    return MockExotelAdapter()


__all__ = [
    "BaseTelephonyAdapter",
    "DEMO_SCENARIO_SCRIPTS",
    "ExotelAdapter",
    "MockExotelAdapter",
    "OutboundCallRequest",
    "OutboundCallResult",
    "TelephonyStatusEvent",
    "build_telephony_adapter",
]
