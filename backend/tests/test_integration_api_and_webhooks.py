"""Integration tests for FastAPI endpoints, RBAC, idempotency, DNC, and webhooks."""

import hashlib
import hmac
import json

import pytest

from app.core.config import Settings
from app.services.workflow_service import WorkflowService


@pytest.mark.asyncio
async def test_auth_and_rbac(api_client, admin_headers, viewer_headers, test_settings: Settings):
    # Unauthenticated request rejected
    unauth = await api_client.get("/api/v1/calls")
    assert unauth.status_code == 401

    # Demo session works
    demo = await api_client.post("/api/v1/auth/demo-session")
    assert demo.status_code == 200
    assert demo.json()["user"]["role"] == "admin"

    # Viewer can read config, cannot mutate config
    read_cfg = await api_client.get("/api/v1/config/llm", headers=viewer_headers)
    assert read_cfg.status_code == 200

    forbidden = await api_client.put(
        "/api/v1/config/llm",
        headers=viewer_headers,
        json={"provider": "mock"},
    )
    assert forbidden.status_code == 403

    allowed = await api_client.put(
        "/api/v1/config/llm",
        headers=admin_headers,
        json={"provider": "mock"},
    )
    assert allowed.status_code == 200


@pytest.mark.asyncio
async def test_call_validation_consent_idempotency_duplicate_and_dnc(
    api_client, operator_headers
):
    # Missing consent -> 400
    no_consent = await api_client.post(
        "/api/v1/calls",
        headers=operator_headers,
        json={
            "guest_name": "Test Guest",
            "phone_number": "+919988776655",
            "consent_given": False,
        },
    )
    assert no_consent.status_code == 400

    # Valid creation with Idempotency-Key
    headers = {**operator_headers, "Idempotency-Key": "idem-key-001"}
    created = await api_client.post(
        "/api/v1/calls",
        headers=headers,
        json={
            "guest_name": "Karan Verma",
            "phone_number": "+919988776655",
            "hotel_name": "Treebo Indiranagar",
            "consent_given": True,
            "simulation_scenario": "positive",
        },
    )
    assert created.status_code == 201
    call_data = created.json()
    call_id = call_data["id"]
    guest_id = call_data["guest_id"]

    # Replay with same Idempotency-Key returns same call
    replayed = await api_client.post(
        "/api/v1/calls",
        headers=headers,
        json={
            "guest_name": "Karan Verma",
            "phone_number": "+919988776655",
            "consent_given": True,
        },
    )
    assert replayed.status_code == 201
    assert replayed.json()["id"] == call_id

    # Duplicate active call on same phone with DIFFERENT idempotency key -> 409
    dup_active = await api_client.post(
        "/api/v1/calls",
        headers=operator_headers,
        json={
            "guest_name": "Karan Verma",
            "phone_number": "+919988776655",
            "consent_given": True,
        },
    )
    assert dup_active.status_code == 409

    # Cancel active call
    cancelled = await api_client.post(
        f"/api/v1/calls/{call_id}/cancel",
        headers=operator_headers,
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"

    # Mark guest Do-Not-Call -> future calls rejected with 403
    dnc_resp = await api_client.post(
        f"/api/v1/guests/{guest_id}/do-not-call",
        headers=operator_headers,
        json={"do_not_call": True},
    )
    assert dnc_resp.status_code == 200

    blocked = await api_client.post(
        "/api/v1/calls",
        headers=operator_headers,
        json={
            "guest_name": "Karan Verma",
            "phone_number": "+919988776655",
            "consent_given": True,
        },
    )
    assert blocked.status_code == 403


@pytest.mark.asyncio
async def test_webhooks_idempotency_and_signature_verification(
    api_client, db_session, operator_headers, test_settings: Settings
):
    # Create call and run positive simulation so a WhatsAppMessage exists
    resp = await api_client.post(
        "/api/v1/calls",
        headers=operator_headers,
        json={
            "guest_name": "Sneha Rao",
            "phone_number": "+919876501234",
            "hotel_name": "Grand Stay",
            "review_url": "https://g.page/r/grandstay/review",
            "consent_given": True,
            "simulation_scenario": "positive",
        },
    )
    assert resp.status_code == 201
    call_id = resp.json()["id"]

    wf = WorkflowService(db_session, test_settings)
    import uuid

    completed = await wf.execute_outbound_call(uuid.UUID(call_id))
    assert completed.exotel_call_sid is not None
    assert len(completed.whatsapp_messages) == 1
    gs_id = completed.whatsapp_messages[0].gupshup_message_id

    # Exotel status webhook (duplicate is ignored)
    exo_payload = {
        "CallSid": completed.exotel_call_sid,
        "Status": "completed",
        "Duration": "65",
        "RecordingUrl": "https://recordings.exotel.com/sample.mp3",
    }
    w1 = await api_client.post("/api/v1/webhooks/exotel/status", json=exo_payload)
    assert w1.status_code == 200
    assert w1.json()["status"] == "ok"

    w2 = await api_client.post("/api/v1/webhooks/exotel/status", json=exo_payload)
    assert w2.status_code == 200
    assert w2.json()["status"] == "ignored"

    # Gupshup delivery webhook transitions status to READ
    gs_payload = {
        "type": "message-event",
        "payload": {
            "gsId": gs_id,
            "type": "read",
            "destination": "919876501234",
            "payload": {},
        },
    }
    test_settings.gupshup_webhook_secret = "super-secret"
    body_bytes = json.dumps(gs_payload).encode("utf-8")
    sig = hmac.new(b"super-secret", body_bytes, hashlib.sha256).hexdigest()

    bad_sig = await api_client.post(
        "/api/v1/webhooks/gupshup/status",
        content=body_bytes,
        headers={"Content-Type": "application/json", "X-Gupshup-Signature": "wrong"},
    )
    assert bad_sig.status_code == 401

    good_sig = await api_client.post(
        "/api/v1/webhooks/gupshup/status",
        content=body_bytes,
        headers={"Content-Type": "application/json", "X-Gupshup-Signature": f"sha256={sig}"},
    )
    assert good_sig.status_code == 200
    assert good_sig.json()["delivery_status"] == "READ"
    test_settings.gupshup_webhook_secret = ""
