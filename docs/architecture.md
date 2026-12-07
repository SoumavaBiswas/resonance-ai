# System Architecture

## Overview

The **AI-Powered Customer Feedback Voice Agent** is implemented as a **Modular Monolith** with asynchronous background workers. It separates synchronous HTTP request handling from outbound telephony, speech processing, LLM reasoning, and WhatsApp notification workflows using PostgreSQL, Redis, Celery, and the **Transactional Outbox Pattern**.

## High-Level Architecture Diagram

```mermaid
flowchart TB
    Admin["Administrator (React + TypeScript SPA)"] -->|"REST API (JWT + RBAC)"| API["FastAPI Backend"]
    API -->|"Atomic Write (Call + Session + OutboxEvent)"| PG[("PostgreSQL 16")]
    API -->|"Enqueue Task (Non-Blocking)"| Redis[("Redis 7")]
    Redis -->|"Task Queue"| Worker["Celery Worker & Beat Outbox Relay"]
    Worker -->|"Read/Write State & Logs"| PG

    Worker -->|"Telephony Adapter"| Tel{"Telephony Provider"}
    Tel -->|"Demo Mode"| MockTel["MockExotelAdapter"]
    Tel -->|"Live Mode"| Exotel["Exotel Connect Voice AI API"]

    Exotel <-->|"AgentStream Bidirectional WebSocket (16-bit PCM)"| WS["FastAPI WebSocket Handler"]
    Exotel -->|"StatusCallback + RecordingUrl"| Webhook["FastAPI Webhook Endpoints"]

    WS --> Engine["Conversation Engine & State Machine"]
    MockTel --> Engine
    Engine --> STT["STT Adapter (OpenAI Whisper / Mock)"]
    Engine --> LLM["LLM Factory (OpenAI / Gemini / Mistral / Mock)"]
    Engine --> TTS["TTS Adapter (OpenAI TTS / Mock)"]

    Worker --> Analyzer["Feedback Analyzer + Deterministic Eligibility"]
    Analyzer -->|"If Eligible"| WA{"WhatsApp Provider"}
    WA -->|"Demo Mode"| MockWA["MockGupshupAdapter"]
    WA -->|"Live Mode"| Gupshup["Gupshup WhatsApp API"]
    Gupshup -->|"DLR V2 Webhooks"| Webhook
```

## Conversation Sequence Diagram

```mermaid
sequenceDiagram
    actor Guest
    participant Tel as Telephony (Exotel / Mock)
    participant Engine as Conversation Engine & FSM
    participant LLM as LLM Provider (OpenAI/Gemini/Mistral/Mock)
    participant DB as PostgreSQL
    participant WA as WhatsApp (Gupshup / Mock)

    Tel->>Engine: Call Answered (start_session)
    Engine->>Guest: "Hello! Am I speaking with {guest_name}?"
    Guest->>Engine: "Yes, speaking."
    Engine->>Guest: "Hi {guest_name}, calling on behalf of {hotel_name}... Is this a convenient time?"
    Guest->>Engine: "Yes, go ahead."
    Engine->>Guest: "Wonderful! How was your overall experience during your stay?"
    Guest->>Engine: "The staff were great, but the food quality could have been better."
    Engine->>LLM: Generate contextual follow-up (avoiding covered topics)
    LLM-->>Engine: Empathetic food quality follow-up
    Engine->>Guest: Follow-up question
    Guest->>Engine: "Breakfast variety was limited. That's all."
    Engine->>Guest: Polite closing & thank you
    Engine->>DB: Persist Transcript & COMPLETED status
    Engine->>LLM: Extract Structured Feedback (Pydantic validated)
    Engine->>DB: Evaluate Deterministic Eligibility & Save FeedbackRecord
    alt Review Eligible == True
        Engine->>WA: Send WhatsApp Review Link (Idempotent)
        WA-->>DB: Store gupshup_message_id & Delivery Status
    end
```

## Conversation State Machine

The call lifecycle is explicitly governed by `ConversationStateMachine` (`backend/app/conversation/state_machine.py`) so the LLM never has unrestricted control over call termination or transitions:

`INITIATED` → `GREETING` → `CONSENT_CHECK` → `OVERALL_FEEDBACK` → `FOLLOW_UP` → `CLOSING` / `COMPLETED` (or `FAILED` on unrecoverable silence/error).

## Reliability Patterns

- **Transactional Outbox (`outbox_events`)**: Every `POST /api/v1/calls` and eligible `WhatsAppMessage` writes its domain entity and `OutboxEvent` in the same ACID database transaction. Celery Beat relays any missed/retryable outbox rows with exponential backoff up to dead-letter status.
- **Idempotency**: `Idempotency-Key` on call creation; unique `(provider, external_event_id)` on `integration_events` for webhooks; unique `idempotency_key` on `whatsapp_messages` plus configurable cooldown window.
- **Duplicate Active Call Guard**: Prevents concurrent active feedback calls to the same phone number (`409 Conflict`).
- **PII Protection**: Structured `structlog` processor automatically masks phone numbers (`+91******3210`) and redacts API keys/tokens across all logs.
