"""Mock Exotel telephony adapter and scenario script definitions for Demo Mode."""

from typing import Any
import uuid

from app.integrations.telephony.base import (
    BaseTelephonyAdapter,
    OutboundCallRequest,
    OutboundCallResult,
    TelephonyStatusEvent,
)
from app.models.enums import CallStatus

DEMO_SCENARIO_SCRIPTS: dict[str, dict[str, Any]] = {
    "positive": {
        "terminal_status": CallStatus.COMPLETED,
        "duration_seconds": 64,
        "guest_utterances": [
            "Yes, speaking.",
            "Yes, sure, now is a good time.",
            "The stay was excellent. The staff were very helpful and the room was clean.",
            "No, that's everything. Thank you!",
        ],
    },
    "negative": {
        "terminal_status": CallStatus.COMPLETED,
        "duration_seconds": 78,
        "guest_utterances": [
            "Yes, this is me.",
            "Yes, go ahead.",
            "The room wasn't clean and the AC wasn't working.",
            "Housekeeping missed the bathroom and the AC kept blowing warm air. Nothing else.",
        ],
    },
    "mixed": {
        "terminal_status": CallStatus.COMPLETED,
        "duration_seconds": 72,
        "guest_utterances": [
            "Yes, speaking.",
            "Sure, I have a minute.",
            "The staff were great, but the food quality could have been better.",
            "Breakfast had very limited variety and the coffee was lukewarm. That's all.",
        ],
    },
    "busy": {
        "terminal_status": CallStatus.BUSY,
        "duration_seconds": 14,
        "guest_utterances": [
            "Yes, speaking.",
            "Sorry, I'm in a meeting right now, it's not a good time.",
        ],
    },
    "no_answer": {
        "terminal_status": CallStatus.NO_ANSWER,
        "duration_seconds": 0,
        "guest_utterances": [],
    },
    "failed": {
        "terminal_status": CallStatus.FAILED,
        "duration_seconds": 0,
        "guest_utterances": [],
    },
    "no_response": {
        "terminal_status": CallStatus.NO_ANSWER,
        "duration_seconds": 18,
        "guest_utterances": ["", ""],
    },
    "end_early": {
        "terminal_status": CallStatus.COMPLETED,
        "duration_seconds": 22,
        "guest_utterances": [
            "Yes, speaking.",
            "Yes, go ahead.",
            "Actually I have to go right now, goodbye.",
        ],
    },
}


class MockExotelAdapter(BaseTelephonyAdapter):
    """In-process mock telephony adapter mirroring Exotel lifecycle events."""

    provider_name = "mock"

    async def initiate_call(self, request: OutboundCallRequest) -> OutboundCallResult:
        scenario = request.scenario or "positive"
        if scenario == "failed":
            return OutboundCallResult(
                external_call_id=f"mock_exo_{uuid.uuid4().hex[:16]}",
                status=CallStatus.FAILED,
                provider="mock",
                raw_response={"simulated": True, "scenario": scenario, "reason": "Carrier unreachable"},
            )
        if scenario == "no_answer":
            return OutboundCallResult(
                external_call_id=f"mock_exo_{uuid.uuid4().hex[:16]}",
                status=CallStatus.NO_ANSWER,
                provider="mock",
                raw_response={"simulated": True, "scenario": scenario, "reason": "Ring timeout"},
            )
        return OutboundCallResult(
            external_call_id=f"mock_exo_{uuid.uuid4().hex[:16]}",
            status=CallStatus.RINGING,
            provider="mock",
            raw_response={"simulated": True, "scenario": scenario},
        )

    async def cancel_call(self, external_call_id: str) -> bool:
        return bool(external_call_id)

    def parse_status_webhook(self, payload: dict[str, Any]) -> TelephonyStatusEvent:
        raw_status = str(payload.get("Status") or "completed").upper()
        try:
            mapped = CallStatus(raw_status)
        except ValueError:
            mapped = CallStatus.COMPLETED
        return TelephonyStatusEvent(
            external_call_id=str(payload.get("CallSid", "")),
            call_id=payload.get("call_id"),
            status=mapped,
            duration_seconds=payload.get("duration_seconds"),
            recording_url=payload.get("RecordingUrl"),
            raw_status=raw_status,
            failure_reason=payload.get("failure_reason"),
        )
