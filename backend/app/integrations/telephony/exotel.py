"""Exotel outbound telephony adapter supporting AgentStream WebSockets and StatusCallbacks."""

from typing import Any

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.core.config import Settings, get_settings
from app.core.exceptions import ExternalIntegrationError
from app.integrations.telephony.base import (
    BaseTelephonyAdapter,
    OutboundCallRequest,
    OutboundCallResult,
    TelephonyStatusEvent,
)
from app.models.enums import CallStatus


class RetryableExotelError(ExternalIntegrationError):
    pass


EXOTEL_STATUS_MAP: dict[str, CallStatus] = {
    "queued": CallStatus.INITIATING,
    "initiated": CallStatus.INITIATING,
    "ringing": CallStatus.RINGING,
    "in-progress": CallStatus.IN_PROGRESS,
    "answered": CallStatus.ANSWERED,
    "completed": CallStatus.COMPLETED,
    "busy": CallStatus.BUSY,
    "no-answer": CallStatus.NO_ANSWER,
    "failed": CallStatus.FAILED,
    "canceled": CallStatus.CANCELLED,
    "cancelled": CallStatus.CANCELLED,
}


class ExotelAdapter(BaseTelephonyAdapter):
    """Real Exotel REST + AgentStream bidirectional WebSocket adapter."""

    provider_name = "exotel"

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self._transport = transport

    def _validate_credentials(self) -> None:
        if not self.settings.is_exotel_configured:
            raise ExternalIntegrationError(
                "Exotel credentials are not fully configured (SID, API key, token, CallerId)",
                error_code="EXOTEL_NOT_CONFIGURED",
            )

    @property
    def _connect_url(self) -> str:
        return (
            f"https://{self.settings.exotel_subdomain}/v1/Accounts/"
            f"{self.settings.exotel_account_sid}/Calls/connect.json"
        )

    async def initiate_call(self, request: OutboundCallRequest) -> OutboundCallResult:
        self._validate_credentials()

        status_callback = (
            f"{self.settings.public_base_url.rstrip('/')}"
            f"{self.settings.api_v1_prefix}/webhooks/exotel/status"
        )
        stream_url = (
            f"{self.settings.public_ws_url.rstrip('/')}"
            f"{self.settings.api_v1_prefix}/webhooks/exotel/stream"
            f"?call_id={request.call_id}&sample-rate=8000"
        )

        form_data: dict[str, str] = {
            "From": request.to_phone,
            "CallerId": self.settings.exotel_caller_id,
            "CallType": "trans",
            "StatusCallback": status_callback,
            "StatusCallbackEvents[0]": "terminal",
            "StatusCallbackContentType": "application/json",
            "Record": "true",
            "CustomField": request.call_id,
        }

        if self.settings.exotel_app_id:
            form_data["Url"] = (
                f"http://my.exotel.com/{self.settings.exotel_account_sid}"
                f"/exoml/start_voice/{self.settings.exotel_app_id}"
            )
        else:
            # Exotel Connect Voice AI API bidirectional streaming
            form_data["StreamUrl"] = stream_url
            form_data["StreamType"] = "bidirectional"

        @retry(
            retry=retry_if_exception_type(RetryableExotelError),
            stop=stop_after_attempt(3),
            wait=wait_exponential(multiplier=1.0, min=1.0, max=6.0),
            reraise=True,
        )
        async def _post_call() -> dict[str, Any]:
            try:
                async with httpx.AsyncClient(
                    auth=(self.settings.exotel_api_key, self.settings.exotel_api_token),
                    timeout=20.0,
                    transport=self._transport,
                ) as client:
                    resp = await client.post(self._connect_url, data=form_data)
            except (httpx.TimeoutException, httpx.ConnectError, httpx.NetworkError) as exc:
                raise RetryableExotelError(f"Exotel network/timeout error: {exc}") from exc

            if resp.status_code in {429, 500, 502, 503, 504}:
                raise RetryableExotelError(f"Exotel transient HTTP {resp.status_code}")
            if resp.status_code >= 400:
                raise ExternalIntegrationError(
                    f"Exotel rejected outbound call ({resp.status_code}): {resp.text}",
                    error_code="EXOTEL_API_ERROR",
                )
            return resp.json()

        data = await _post_call()
        call_obj = data.get("Call") or data
        sid = str(call_obj.get("Sid") or call_obj.get("sid") or "")
        raw_status = str(call_obj.get("Status") or "queued").lower()
        mapped = EXOTEL_STATUS_MAP.get(raw_status, CallStatus.INITIATING)
        return OutboundCallResult(
            external_call_id=sid,
            status=mapped,
            provider="exotel",
            raw_response=data,
        )

    async def cancel_call(self, external_call_id: str) -> bool:
        self._validate_credentials()
        if not external_call_id:
            return False
        url = (
            f"https://{self.settings.exotel_subdomain}/v1/Accounts/"
            f"{self.settings.exotel_account_sid}/Calls/{external_call_id}.json"
        )
        try:
            async with httpx.AsyncClient(
                auth=(self.settings.exotel_api_key, self.settings.exotel_api_token),
                timeout=15.0,
                transport=self._transport,
            ) as client:
                resp = await client.post(url, data={"Status": "completed"})
            return resp.status_code < 400
        except httpx.HTTPError:
            return False

    def parse_status_webhook(self, payload: dict[str, Any]) -> TelephonyStatusEvent:
        sid = str(payload.get("CallSid") or payload.get("Sid") or "")
        raw_status = str(payload.get("Status") or payload.get("CallStatus") or "").lower()
        mapped = EXOTEL_STATUS_MAP.get(raw_status, CallStatus.FAILED)
        call_id = payload.get("CustomField") or payload.get("call_id")
        duration_val = payload.get("ConversationDuration") or payload.get("Duration")
        duration_seconds: int | None = None
        if duration_val is not None and str(duration_val).isdigit():
            duration_seconds = int(duration_val)
        recording_url = payload.get("RecordingUrl")
        failure_reason = payload.get("Reason") or (
            f"Exotel call ended with status '{raw_status}'"
            if mapped in {CallStatus.FAILED, CallStatus.BUSY, CallStatus.NO_ANSWER}
            else None
        )
        return TelephonyStatusEvent(
            external_call_id=sid,
            call_id=str(call_id) if call_id else None,
            status=mapped,
            duration_seconds=duration_seconds,
            recording_url=str(recording_url) if recording_url else None,
            raw_status=raw_status,
            failure_reason=failure_reason,
        )
