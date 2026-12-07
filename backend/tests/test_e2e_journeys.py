"""End-to-end journey tests covering all feedback scenarios, failures, and interactive turns."""

import uuid

import pytest

from app.core.config import Settings
from app.integrations.whatsapp.base import BaseWhatsAppAdapter, WhatsAppSendRequest
from app.core.exceptions import ExternalIntegrationError
from app.services.workflow_service import WorkflowService


@pytest.mark.asyncio
async def test_e2e_positive_negative_mixed_busy_failed_journeys(
    api_client, db_session, operator_headers, test_settings: Settings
):
    wf = WorkflowService(db_session, test_settings)

    # 1. Positive journey -> WhatsApp review link triggered
    pos_resp = await api_client.post(
        "/api/v1/calls",
        headers=operator_headers,
        json={
            "guest_name": "Aarav",
            "phone_number": "+919000000001",
            "hotel_name": "Lotus Suites",
            "review_url": "https://g.page/r/lotus/review",
            "consent_given": True,
            "simulation_scenario": "positive",
        },
    )
    assert pos_resp.status_code == 201
    pos_call = await wf.execute_outbound_call(uuid.UUID(pos_resp.json()["id"]))
    assert pos_call.status == "COMPLETED"
    assert pos_call.feedback is not None
    assert pos_call.feedback.overall_sentiment == "positive"
    assert pos_call.feedback.review_eligible is True
    assert len(pos_call.whatsapp_messages) == 1
    assert pos_call.whatsapp_messages[0].status == "DELIVERED"

    # 2. Negative journey -> complaints extracted, NO WhatsApp sent
    neg_resp = await api_client.post(
        "/api/v1/calls",
        headers=operator_headers,
        json={
            "guest_name": "Priya",
            "phone_number": "+919000000002",
            "hotel_name": "Lotus Suites",
            "review_url": "https://g.page/r/lotus/review",
            "consent_given": True,
            "simulation_scenario": "negative",
        },
    )
    neg_call = await wf.execute_outbound_call(uuid.UUID(neg_resp.json()["id"]))
    assert neg_call.status == "COMPLETED"
    assert neg_call.feedback is not None
    assert neg_call.feedback.overall_sentiment == "negative"
    assert len(neg_call.feedback.complaints) >= 1
    assert neg_call.feedback.review_eligible is False
    assert len(neg_call.whatsapp_messages) == 0

    # 3. Mixed journey -> mixed sentiment, NO WhatsApp sent
    mix_resp = await api_client.post(
        "/api/v1/calls",
        headers=operator_headers,
        json={
            "guest_name": "Rohan",
            "phone_number": "+919000000003",
            "hotel_name": "Azure Bay",
            "review_url": "https://g.page/r/azure/review",
            "consent_given": True,
            "simulation_scenario": "mixed",
        },
    )
    mix_call = await wf.execute_outbound_call(uuid.UUID(mix_resp.json()["id"]))
    assert mix_call.status == "COMPLETED"
    assert mix_call.feedback is not None
    assert mix_call.feedback.overall_sentiment == "mixed"
    assert mix_call.feedback.review_eligible is False
    assert len(mix_call.whatsapp_messages) == 0

    # 4. Busy guest -> BUSY status, no feedback
    busy_resp = await api_client.post(
        "/api/v1/calls",
        headers=operator_headers,
        json={
            "guest_name": "Neha",
            "phone_number": "+919000000004",
            "consent_given": True,
            "simulation_scenario": "busy",
        },
    )
    busy_call = await wf.execute_outbound_call(uuid.UUID(busy_resp.json()["id"]))
    assert busy_call.status == "BUSY"
    assert busy_call.feedback is None

    # 5. Failed call & Retry
    fail_resp = await api_client.post(
        "/api/v1/calls",
        headers=operator_headers,
        json={
            "guest_name": "Vikram",
            "phone_number": "+919000000005",
            "consent_given": True,
            "simulation_scenario": "failed",
        },
    )
    fail_call = await wf.execute_outbound_call(uuid.UUID(fail_resp.json()["id"]))
    assert fail_call.status == "FAILED"

    retry_resp = await api_client.post(
        f"/api/v1/calls/{fail_call.id}/retry",
        headers=operator_headers,
    )
    assert retry_resp.status_code == 200
    assert retry_resp.json()["retry_count"] == 1

    # 6. Analytics overview reflects all completed/failed/sentiment counts
    overview = await api_client.get("/api/v1/analytics/overview", headers=operator_headers)
    assert overview.status_code == 200
    ov = overview.json()
    assert ov["completed_calls"] == 3
    assert ov["positive_feedback"] == 1
    assert ov["negative_feedback"] == 1
    assert ov["mixed_feedback"] == 1
    assert ov["whatsapp_delivered"] == 1


@pytest.mark.asyncio
async def test_e2e_interactive_turn_by_turn_simulation(api_client, operator_headers):
    created = await api_client.post(
        "/api/v1/calls",
        headers=operator_headers,
        json={
            "guest_name": "Maya",
            "phone_number": "+919000000099",
            "hotel_name": "Emerald Inn",
            "review_url": "https://g.page/r/emerald/review",
            "consent_given": True,
            "simulation_scenario": "interactive",
        },
    )
    assert created.status_code == 201
    call_id = created.json()["id"]

    # Turn 0: Initiate greeting
    t0 = await api_client.post(
        f"/api/v1/calls/{call_id}/simulate/turn",
        headers=operator_headers,
        json={"guest_utterance": ""},
    )
    assert t0.status_code == 200
    assert "Am I speaking with Maya" in t0.json()["ai_reply"]

    # Turn 1: Confirm identity
    t1 = await api_client.post(
        f"/api/v1/calls/{call_id}/simulate/turn",
        headers=operator_headers,
        json={"guest_utterance": "Yes, speaking."},
    )
    assert t1.json()["conversation_state"] == "CONSENT_CHECK"

    # Turn 2: Consent
    t2 = await api_client.post(
        f"/api/v1/calls/{call_id}/simulate/turn",
        headers=operator_headers,
        json={"guest_utterance": "Sure, happy to share feedback."},
    )
    assert t2.json()["conversation_state"] == "OVERALL_FEEDBACK"

    # Turn 3: Positive overall feedback
    t3 = await api_client.post(
        f"/api/v1/calls/{call_id}/simulate/turn",
        headers=operator_headers,
        json={
            "guest_utterance": "The stay was wonderful! Clean room and super helpful staff."
        },
    )
    assert t3.json()["conversation_state"] == "FOLLOW_UP"

    # Turn 4: End conversation
    t4 = await api_client.post(
        f"/api/v1/calls/{call_id}/simulate/turn",
        headers=operator_headers,
        json={"guest_utterance": "No, that's all!"},
    )
    body = t4.json()
    assert body["should_end_call"] is True
    assert body["call_status"] == "COMPLETED"
    assert body["feedback"]["overall_sentiment"] == "positive"
    assert body["feedback"]["review_eligible"] is True
    assert body["whatsapp_message"]["status"] == "DELIVERED"


@pytest.mark.asyncio
async def test_e2e_whatsapp_failure_recorded_gracefully(
    api_client, db_session, operator_headers, test_settings: Settings, monkeypatch
):
    class FailingWhatsApp(BaseWhatsAppAdapter):
        provider_name = "gupshup"

        async def send_review_message(self, request: WhatsAppSendRequest):
            raise ExternalIntegrationError("Gupshup 503 unavailable")

        def parse_delivery_webhook(self, payload):
            return None

    monkeypatch.setattr(
        "app.services.workflow_service.build_whatsapp_adapter",
        lambda *args, **kwargs: FailingWhatsApp(),
    )

    resp = await api_client.post(
        "/api/v1/calls",
        headers=operator_headers,
        json={
            "guest_name": "Arjun",
            "phone_number": "+919000000077",
            "review_url": "https://g.page/r/hotel/review",
            "consent_given": True,
            "simulation_scenario": "positive",
        },
    )
    wf = WorkflowService(db_session, test_settings)
    call = await wf.execute_outbound_call(uuid.UUID(resp.json()["id"]))
    assert call.status == "COMPLETED"
    assert len(call.whatsapp_messages) == 1
    assert call.whatsapp_messages[0].status == "FAILED"
    assert call.whatsapp_messages[0].retry_count == 1
