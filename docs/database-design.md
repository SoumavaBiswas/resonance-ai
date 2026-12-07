# Database Design

The platform uses **PostgreSQL 16** with **SQLAlchemy 2.x** and **Alembic** migrations (`backend/alembic/versions/0001_initial_schema.py`). All primary keys are **UUIDs** and all timestamps are stored in **UTC** (`DateTime(timezone=True)`).

## Entity Relationship Diagram

```mermaid
erDiagram
    GUESTS ||--o{ CALLS : "has"
    GUESTS ||--o{ FEEDBACK_RECORDS : "provides"
    GUESTS ||--o{ WHATSAPP_MESSAGES : "receives"
    CALLS ||--|| CONVERSATION_SESSIONS : "owns"
    CONVERSATION_SESSIONS ||--o{ CONVERSATION_MESSAGES : "contains"
    CALLS ||--o| FEEDBACK_RECORDS : "produces"
    CALLS ||--o{ WHATSAPP_MESSAGES : "triggers"
    FEEDBACK_RECORDS ||--o{ WHATSAPP_MESSAGES : "justifies"
    CALLS ||--o{ INTEGRATION_EVENTS : "correlates"
    CALLS ||--o{ LLM_USAGE_LOGS : "records"

    GUESTS {
        uuid id PK
        string name
        string phone_number UK
        string preferred_language
        boolean do_not_call
        boolean whatsapp_opt_in
        string last_hotel_name
        datetime created_at
    }

    CALLS {
        uuid id PK
        uuid guest_id FK
        string idempotency_key UK
        string guest_name
        string phone_number
        string hotel_name
        string status
        boolean consent_given
        boolean whatsapp_consent
        boolean is_simulated
        string simulation_scenario
        string telephony_provider
        string exotel_call_sid UK
        string recording_url
        integer duration_seconds
        integer retry_count
        datetime created_at
    }

    CONVERSATION_SESSIONS {
        uuid id PK
        uuid call_id FK,UK
        string state
        string detected_language
        integer turn_count
        jsonb covered_topics
        string llm_provider
        string llm_model
    }

    CONVERSATION_MESSAGES {
        uuid id PK
        uuid session_id FK
        uuid call_id FK
        string speaker
        integer sequence_number
        text content
        string state_at_turn
        float stt_confidence
        datetime timestamp
    }

    FEEDBACK_RECORDS {
        uuid id PK
        uuid call_id FK,UK
        uuid guest_id FK
        string overall_sentiment
        integer satisfaction_score
        jsonb categories
        jsonb complaints
        jsonb suggestions
        text summary
        boolean unresolved_serious_complaint
        boolean review_eligible
        text eligibility_reason
    }

    WHATSAPP_MESSAGES {
        uuid id PK
        uuid call_id FK
        uuid guest_id FK
        uuid feedback_id FK
        string idempotency_key UK
        string provider
        string destination_phone
        string gupshup_message_id UK
        string status
        datetime sent_at
        datetime delivered_at
    }

    INTEGRATION_EVENTS {
        uuid id PK
        string provider
        string event_type
        string external_event_id
        uuid call_id FK
        jsonb payload
        string status
    }

    OUTBOX_EVENTS {
        uuid id PK
        string aggregate_type
        uuid aggregate_id
        string event_type
        string idempotency_key UK
        jsonb payload
        string status
        integer retry_count
        datetime next_attempt_at
    }

    LLM_USAGE_LOGS {
        uuid id PK
        uuid call_id FK
        string provider
        string model
        string operation
        integer total_tokens
        float latency_ms
        boolean success
    }

    AUDIT_LOGS {
        uuid id PK
        string actor_email
        string actor_role
        string action
        string resource_type
        string resource_id
        jsonb details
        string correlation_id
    }
```

## Core Tables & Constraints

1. **`guests`**: Lightweight reusable guest table indexed by unique `phone_number` for DNC (`do_not_call`) and consent association.
2. **`calls`**: Central outbound call lifecycle record with unique `idempotency_key`, unique `exotel_call_sid`, composite indexes on `(status, created_at)` and `(hotel_name, created_at)`.
3. **`conversation_sessions`**: 1-to-1 per call tracking FSM `state`, `turn_count`, `silence_count`, `ambiguity_count`, and `covered_topics`.
4. **`conversation_messages`**: Ordered transcript turns with unique `(session_id, sequence_number)`.
5. **`feedback_records`**: Validated structured feedback, category sentiments, complaints, and deterministic `review_eligible` flag + reasoning.
6. **`whatsapp_messages`**: Tracks review link notifications, unique `idempotency_key`, unique `gupshup_message_id`, and DLR timestamps (`sent_at`, `delivered_at`, `read_at`).
7. **`integration_events`**: Webhook deduplication table enforcing unique `(provider, external_event_id)`.
8. **`outbox_events`**: Transactional outbox guaranteeing reliable Celery execution with `next_attempt_at` exponential backoff.
9. **`llm_usage_logs`**: Tracks tokens, latency (ms), and failures per provider/model.
10. **`audit_logs`**: Immutable administrative & security audit trail with `correlation_id`.
11. **`system_configs`**: Persistent runtime configuration overrides for LLM and Integration modes.
