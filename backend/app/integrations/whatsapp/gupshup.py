"""Gupshup WhatsApp API adapter with template support and V2 DLR webhook parsing."""

import json
import re
from typing import Any

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.core.config import Settings, get_settings
from app.core.exceptions import ExternalIntegrationError
from app.integrations.whatsapp.base import (
    BaseWhatsAppAdapter,
    WhatsAppDeliveryEvent,
    WhatsAppSendRequest,
    WhatsAppSendResult,
)
from app.models.enums import WhatsAppStatus


class RetryableGupshupError(ExternalIntegrationError):
    pass


GUPSHUP_STATUS_MAP: dict[str, WhatsAppStatus] = {
    "enqueued": WhatsAppStatus.ENQUEUED,
    "submitted": WhatsAppStatus.SENT,
    "sent": WhatsAppStatus.SENT,
    "delivered": WhatsAppStatus.DELIVERED,
    "read": WhatsAppStatus.READ,
    "failed": WhatsAppStatus.FAILED,
}


def normalize_gupshup_phone(phone: str) -> str:
    """Strip non-digits (including leading +) as required by Gupshup WhatsApp API."""
    return re.sub(r"\D", "", phone)


class GupshupAdapter(BaseWhatsAppAdapter):
    """Real Gupshup WhatsApp API adapter."""

    provider_name = "gupshup"
    TEMPLATE_ENDPOINT = "https://api.gupshup.io/wa/api/v1/template/msg"
    SESSION_ENDPOINT = "https://api.gupshup.io/wa/api/v1/msg"

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self._transport = transport

    def _validate_credentials(self) -> None:
        if not self.settings.is_gupshup_configured:
            raise ExternalIntegrationError(
                "Gupshup credentials are not fully configured (API key, app name, source number)",
                error_code="GUPSHUP_NOT_CONFIGURED",
            )

    async def send_review_message(self, request: WhatsAppSendRequest) -> WhatsAppSendResult:
        self._validate_credentials()

        destination = normalize_gupshup_phone(request.destination_phone)
        source = normalize_gupshup_phone(self.settings.gupshup_source_number)
        template_id = request.template_id or self.settings.gupshup_template_id

        headers = {
            "apikey": self.settings.gupshup_api_key,
            "Content-Type": "application/x-www-form-urlencoded",
        }

        if template_id:
            endpoint = self.TEMPLATE_ENDPOINT
            form_data = {
                "channel": "whatsapp",
                "source": source,
                "destination": destination,
                "src.name": self.settings.gupshup_app_name,
                "template": json.dumps(
                    {
                        "id": template_id,
                        "params": [request.guest_name, request.review_url],
                    }
                ),
            }
        else:
            endpoint = self.SESSION_ENDPOINT
            form_data = {
                "channel": "whatsapp",
                "source": source,
                "destination": destination,
                "src.name": self.settings.gupshup_app_name,
                "message": json.dumps({"type": "text", "text": request.message_content}),
            }

        @retry(
            retry=retry_if_exception_type(RetryableGupshupError),
            stop=stop_after_attempt(3),
            wait=wait_exponential(multiplier=1.0, min=1.0, max=6.0),
            reraise=True,
        )
        async def _post_message() -> dict[str, Any]:
            try:
                async with httpx.AsyncClient(
                    timeout=15.0,
                    transport=self._transport,
                ) as client:
                    resp = await client.post(endpoint, headers=headers, data=form_data)
            except (httpx.TimeoutException, httpx.ConnectError, httpx.NetworkError) as exc:
                raise RetryableGupshupError(f"Gupshup network/timeout error: {exc}") from exc

            if resp.status_code in {429, 500, 502, 503, 504}:
                raise RetryableGupshupError(f"Gupshup transient HTTP {resp.status_code}")
            if resp.status_code >= 400:
                raise ExternalIntegrationError(
                    f"Gupshup rejected WhatsApp message ({resp.status_code}): {resp.text}",
                    error_code="GUPSHUP_API_ERROR",
                )
            return resp.json()

        data = await _post_message()
        message_id = str(data.get("messageId") or "")
        raw_status = str(data.get("status") or "submitted").lower()
        mapped = GUPSHUP_STATUS_MAP.get(raw_status, WhatsAppStatus.ENQUEUED)

        return WhatsAppSendResult(
            external_message_id=message_id,
            status=mapped,
            provider="gupshup",
            raw_response=data,
        )

    def parse_delivery_webhook(self, payload: dict[str, Any]) -> WhatsAppDeliveryEvent | None:
        if payload.get("type") != "message-event":
            return None
        inner = payload.get("payload") or {}
        gs_id = inner.get("gsId") or inner.get("id")
        if not gs_id:
            return None
        raw_type = str(inner.get("type") or "").lower()
        mapped = GUPSHUP_STATUS_MAP.get(raw_type)
        if not mapped:
            return None
        nested = inner.get("payload") or {}
        reason = nested.get("reason") or None
        return WhatsAppDeliveryEvent(
            external_message_id=str(gs_id),
            status=mapped,
            raw_event_type=raw_type,
            reason=str(reason) if reason else None,
        )
