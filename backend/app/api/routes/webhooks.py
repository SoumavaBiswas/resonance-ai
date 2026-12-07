"""Exotel telephony (HTTP + AgentStream WebSocket) and Gupshup WhatsApp webhooks."""

import base64
from datetime import timedelta
import json
from typing import Any
import uuid

from fastapi import APIRouter, Depends, Header, Query, Request, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.database import get_async_session_factory, get_db, utc_now
from app.core.exceptions import UnauthorizedError
from app.core.logging import get_logger
from app.core.security import verify_webhook_secret_header
from app.integrations.speech.stt import build_stt_adapter
from app.integrations.telephony.exotel import ExotelAdapter
from app.integrations.whatsapp.gupshup import GupshupAdapter
from app.models.entities import Call, ConversationSession, IntegrationEvent, WhatsAppMessage
from app.models.enums import (
    CallStatus,
    ConversationState,
    IntegrationEventStatus,
    WhatsAppStatus,
)
from app.services.workflow_service import WorkflowService

router = APIRouter(prefix="/webhooks", tags=["Webhooks"])
logger = get_logger(__name__)


async def _parse_request_payload(request: Request) -> dict[str, Any]:
    content_type = request.headers.get("content-type", "")
    if "application/json" in content_type:
        data = await request.json()
        return data if isinstance(data, dict) else {"raw": data}
    form = await request.form()
    return dict(form)


async def _record_idempotent_event(
    db: AsyncSession,
    *,
    provider: str,
    event_type: str,
    external_event_id: str,
    payload: dict[str, Any],
    call_id: uuid.UUID | None = None,
) -> tuple[IntegrationEvent | None, bool]:
    """Insert IntegrationEvent idempotently. Returns (event, is_duplicate)."""
    event = IntegrationEvent(
        provider=provider,
        event_type=event_type,
        external_event_id=external_event_id,
        call_id=call_id,
        payload=payload,
        status=IntegrationEventStatus.RECEIVED.value,
    )
    db.add(event)
    try:
        await db.flush()
        return event, False
    except IntegrityError:
        await db.rollback()
        return None, True


@router.post("/exotel/status")
async def exotel_status_webhook(
    request: Request,
    x_exotel_signature: str | None = Header(default=None),
    token: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    if not await verify_webhook_secret_header(
        request, settings.exotel_webhook_secret, x_exotel_signature, token
    ):
        raise UnauthorizedError("Invalid Exotel webhook signature")

    payload = await _parse_request_payload(request)
    event_data = ExotelAdapter(settings).parse_status_webhook(payload)
    external_event_id = (
        f"{event_data.external_call_id or 'unknown'}:{event_data.raw_status or 'status'}"
    )

    call: Call | None = None
    if event_data.call_id:
        try:
            call = await db.get(Call, uuid.UUID(event_data.call_id))
        except ValueError:
            call = None
    if call is None and event_data.external_call_id:
        call = (
            await db.execute(
                select(Call).where(Call.exotel_call_sid == event_data.external_call_id)
            )
        ).scalar_one_or_none()

    int_event, is_dup = await _record_idempotent_event(
        db,
        provider="exotel",
        event_type=f"status.{event_data.raw_status}",
        external_event_id=external_event_id,
        payload=payload,
        call_id=call.id if call else None,
    )
    if is_dup:
        return {"status": "ignored", "reason": "duplicate_event"}

    if call is not None:
        call.status = event_data.status.value
        if event_data.external_call_id and not call.exotel_call_sid:
            call.exotel_call_sid = event_data.external_call_id
        if event_data.duration_seconds is not None:
            call.duration_seconds = event_data.duration_seconds
        if event_data.recording_url:
            call.recording_url = event_data.recording_url
            call.recording_expires_at = utc_now() + timedelta(
                days=settings.recording_retention_days
            )
        if event_data.failure_reason:
            call.failure_reason = event_data.failure_reason

        if event_data.status in {
            CallStatus.COMPLETED,
            CallStatus.FAILED,
            CallStatus.BUSY,
            CallStatus.NO_ANSWER,
            CallStatus.CANCELLED,
        }:
            call.ended_at = call.ended_at or utc_now()

        await db.flush()
        if event_data.status == CallStatus.COMPLETED and call.feedback is None:
            wf = WorkflowService(db, settings)
            await wf.finalize_conversation_and_analyze(call.id, auto_dispatch_whatsapp=True)

    if int_event is not None:
        int_event.status = IntegrationEventStatus.PROCESSED.value
        int_event.processed_at = utc_now()
    await db.commit()

    return {"status": "ok", "call_id": str(call.id) if call else None}


@router.post("/exotel/audio")
async def exotel_audio_turn_webhook(
    request: Request,
    x_exotel_signature: str | None = Header(default=None),
    token: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Turn-based Exotel audio/speech webhook for non-WebSocket Flow Builder applets."""
    if not await verify_webhook_secret_header(
        request, settings.exotel_webhook_secret, x_exotel_signature, token
    ):
        raise UnauthorizedError("Invalid Exotel webhook signature")

    payload = await _parse_request_payload(request)
    call_id_str = str(payload.get("call_id") or payload.get("CustomField") or "")
    call_sid = str(payload.get("CallSid") or "")
    transcript_hint = str(payload.get("SpeechResult") or payload.get("transcript") or "")
    audio_b64 = payload.get("audio_base64")
    event_id = str(payload.get("event_id") or f"{call_sid}:{payload.get('turn', uuid.uuid4().hex)}")

    call: Call | None = None
    if call_id_str:
        try:
            call = await db.get(Call, uuid.UUID(call_id_str))
        except ValueError:
            call = None
    if call is None and call_sid:
        call = (
            await db.execute(select(Call).where(Call.exotel_call_sid == call_sid))
        ).scalar_one_or_none()
    if call is None:
        return {"status": "ignored", "reason": "call_not_found"}

    int_event, is_dup = await _record_idempotent_event(
        db,
        provider="exotel",
        event_type="audio.turn",
        external_event_id=event_id,
        payload={"call_sid": call_sid, "has_audio": bool(audio_b64)},
        call_id=call.id,
    )
    if is_dup:
        return {"status": "ignored", "reason": "duplicate_event"}

    utterance = transcript_hint
    if not utterance and isinstance(audio_b64, str) and audio_b64:
        raw_audio = base64.b64decode(audio_b64)
        stt = build_stt_adapter(settings)
        stt_res = await stt.transcribe(raw_audio, audio_format="wav")
        utterance = stt_res.text

    wf = WorkflowService(db, settings)
    updated_call, turn_out = await wf.process_interactive_turn(call.id, utterance)

    if int_event is not None:
        int_event.status = IntegrationEventStatus.PROCESSED.value
        int_event.processed_at = utc_now()
    await db.commit()

    return {
        "status": "ok",
        "call_id": str(updated_call.id),
        "ai_reply": turn_out.ai_text,
        "should_end_call": turn_out.should_end_call,
        "conversation_state": turn_out.next_state.value,
    }


@router.websocket("/exotel/stream")
async def exotel_agentstream_websocket(
    websocket: WebSocket,
    call_id: str | None = Query(default=None),
    sample_rate: int = Query(default=8000, alias="sample-rate"),
) -> None:
    """Exotel AgentStream bidirectional WebSocket media handler (16-bit PCM base64)."""
    await websocket.accept()
    settings = get_settings()
    factory = get_async_session_factory()

    resolved_call_id: uuid.UUID | None = None
    if call_id:
        try:
            resolved_call_id = uuid.UUID(call_id)
        except ValueError:
            resolved_call_id = None

    stream_sid: str = ""
    audio_buffer = bytearray()
    # Flush ~1.6 seconds of 16-bit mono PCM per turn chunk (sample_rate * 2 bytes/sec * 1.6s)
    turn_byte_threshold = max(3200, int(sample_rate * 2 * 1.6))

    async def _send_tts_frames(tts_bytes: bytes) -> None:
        chunk_size = 3200  # strict multiple of 320 bytes
        for offset in range(0, len(tts_bytes), chunk_size):
            chunk = tts_bytes[offset : offset + chunk_size]
            if len(chunk) % 320 != 0:
                chunk = chunk + (b"\x00" * (320 - (len(chunk) % 320)))
            await websocket.send_text(
                json.dumps(
                    {
                        "event": "media",
                        "stream_sid": stream_sid,
                        "media": {"payload": base64.b64encode(chunk).decode("ascii")},
                    }
                )
            )
        await websocket.send_text(
            json.dumps(
                {
                    "event": "mark",
                    "stream_sid": stream_sid,
                    "mark": {"name": "ai_turn_end"},
                }
            )
        )

    try:
        while True:
            raw_msg = await websocket.receive_text()
            frame = json.loads(raw_msg)
            event_type = frame.get("event")

            if event_type == "connected":
                continue

            if event_type == "start":
                stream_sid = str(frame.get("stream_sid") or "")
                custom_params = (frame.get("start") or {}).get("custom_parameters") or {}
                if not resolved_call_id and custom_params.get("call_id"):
                    try:
                        resolved_call_id = uuid.UUID(str(custom_params["call_id"]))
                    except ValueError:
                        pass

                if resolved_call_id:
                    async with factory() as db:
                        wf = WorkflowService(db, settings)
                        _, turn_out = await wf.process_interactive_turn(resolved_call_id, "")
                        if turn_out.tts_result and turn_out.tts_result.audio_bytes:
                            await _send_tts_frames(turn_out.tts_result.audio_bytes)

            elif event_type == "media":
                payload_b64 = (frame.get("media") or {}).get("payload")
                if not payload_b64 or not resolved_call_id:
                    continue
                audio_buffer.extend(base64.b64decode(payload_b64))
                if len(audio_buffer) >= turn_byte_threshold:
                    chunk_pcm = bytes(audio_buffer)
                    audio_buffer.clear()
                    stt = build_stt_adapter(settings)
                    stt_res = await stt.transcribe(
                        chunk_pcm, audio_format="pcm", sample_rate=sample_rate
                    )
                    if stt_res.text:
                        async with factory() as db:
                            wf = WorkflowService(db, settings)
                            _, turn_out = await wf.process_interactive_turn(
                                resolved_call_id, stt_res.text
                            )
                            if turn_out.tts_result and turn_out.tts_result.audio_bytes:
                                await _send_tts_frames(turn_out.tts_result.audio_bytes)
                            if turn_out.should_end_call:
                                await websocket.close(code=1000)
                                break

            elif event_type == "stop":
                if resolved_call_id:
                    async with factory() as db:
                        call = await db.get(Call, resolved_call_id)
                        if call and call.status not in {
                            CallStatus.COMPLETED.value,
                            CallStatus.FAILED.value,
                        }:
                            call.status = CallStatus.COMPLETED.value
                            call.ended_at = utc_now()
                            await db.flush()
                            await WorkflowService(db, settings).finalize_conversation_and_analyze(
                                resolved_call_id, auto_dispatch_whatsapp=True
                            )
                break
    except WebSocketDisconnect:
        logger.info("exotel_stream_disconnected", call_id=str(resolved_call_id))


@router.post("/gupshup/status")
async def gupshup_status_webhook(
    request: Request,
    x_gupshup_signature: str | None = Header(default=None),
    token: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    if not await verify_webhook_secret_header(
        request, settings.gupshup_webhook_secret, x_gupshup_signature, token
    ):
        raise UnauthorizedError("Invalid Gupshup webhook signature")

    payload = await _parse_request_payload(request)
    event_data = GupshupAdapter(settings).parse_delivery_webhook(payload)
    if event_data is None:
        return {"status": "ignored", "reason": "non_delivery_event"}

    external_event_id = f"{event_data.external_message_id}:{event_data.raw_event_type}"
    wa_msg = (
        await db.execute(
            select(WhatsAppMessage).where(
                WhatsAppMessage.gupshup_message_id == event_data.external_message_id
            )
        )
    ).scalar_one_or_none()

    int_event, is_dup = await _record_idempotent_event(
        db,
        provider="gupshup",
        event_type=f"message.{event_data.raw_event_type}",
        external_event_id=external_event_id,
        payload=payload,
        call_id=wa_msg.call_id if wa_msg else None,
    )
    if is_dup:
        return {"status": "ignored", "reason": "duplicate_event"}

    if wa_msg is not None:
        wa_msg.status = event_data.status.value
        if event_data.status == WhatsAppStatus.SENT and not wa_msg.sent_at:
            wa_msg.sent_at = utc_now()
        elif event_data.status == WhatsAppStatus.DELIVERED:
            wa_msg.delivered_at = wa_msg.delivered_at or utc_now()
        elif event_data.status == WhatsAppStatus.READ:
            wa_msg.read_at = wa_msg.read_at or utc_now()
        elif event_data.status == WhatsAppStatus.FAILED and event_data.reason:
            wa_msg.error_reason = event_data.reason

    if int_event is not None:
        int_event.status = IntegrationEventStatus.PROCESSED.value
        int_event.processed_at = utc_now()
    await db.commit()

    return {
        "status": "ok",
        "whatsapp_message_id": str(wa_msg.id) if wa_msg else None,
        "delivery_status": event_data.status.value,
    }
