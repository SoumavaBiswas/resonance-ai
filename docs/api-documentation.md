# API Documentation

Interactive OpenAPI / Swagger docs are available at `http://localhost:8000/docs` when running the backend.

## Authentication & RBAC

All `/api/v1/*` endpoints (except `/auth/*`, `/webhooks/*`, and `/health*`) require a JWT Bearer token (`Authorization: Bearer <token>`).

- `POST /api/v1/auth/login` — Authenticate with email/password (`admin`, `operator`, or `viewer`).
- `POST /api/v1/auth/demo-session` — Obtain a demo admin JWT (only available when `ALLOW_DEMO_AUTH=true`).
- `GET /api/v1/auth/me` — Inspect current authenticated principal.

## Call Management

- `POST /api/v1/calls` (`admin` / `operator`)
  - Supports `Idempotency-Key` header.
  - Validates `consent_given=true`, E.164 phone format, Do-Not-Call flag (`403`), and active call conflicts (`409`).
  - Creates call + session + outbox event and triggers async execution (`201 Created`).
- `GET /api/v1/calls` — Paginated list with `search`, `status`, `sentiment`, `hotel_name`, `date_from`, `date_to`, `is_simulated`.
- `GET /api/v1/calls/{call_id}` — Full call detail including guest info, transcript, feedback analysis, and WhatsApp status.
- `POST /api/v1/calls/{call_id}/retry` — Retry failed/busy/no-answer calls up to `max_retries`.
- `POST /api/v1/calls/{call_id}/cancel` — Cancel an active/scheduled call.
- `POST /api/v1/guests/{guest_id}/do-not-call` — Mark/unmark a guest Do-Not-Call.

## Conversation & Simulation

- `GET /api/v1/calls/{call_id}/transcript` — Ordered list of transcript utterances.
- `GET /api/v1/calls/{call_id}/conversation` — Conversation session state & transcript.
- `POST /api/v1/calls/{call_id}/simulate/run` — Execute a simulated scenario immediately.
- `POST /api/v1/calls/{call_id}/simulate/turn` — Advance an `interactive` demo call by one guest utterance.

## Feedback & Analytics

- `GET /api/v1/feedback` — Paginated extracted feedback records (filterable by `sentiment`, `review_eligible`).
- `GET /api/v1/feedback/{feedback_id}` — Single feedback record.
- `GET /api/v1/analytics/overview` — KPI totals, completion rate, average duration, average satisfaction, WhatsApp delivery rate.
- `GET /api/v1/analytics/sentiment` — Sentiment counts and percentages.
- `GET /api/v1/analytics/call-trends` — Daily call & sentiment trends.

## Configuration (`PUT` requires `admin` role)

- `GET /api/v1/config/llm` & `PUT /api/v1/config/llm`
- `GET /api/v1/config/integrations` & `PUT /api/v1/config/integrations`

## Webhooks

- `POST /api/v1/webhooks/exotel/status` — Exotel call lifecycle + `RecordingUrl` callback (HMAC-SHA256 verified when `EXOTEL_WEBHOOK_SECRET` is set; deduplicated via `integration_events`).
- `POST /api/v1/webhooks/exotel/audio` — Turn-based Exotel Flow Builder audio/transcript callback.
- `WS /api/v1/webhooks/exotel/stream` — Exotel AgentStream bidirectional 16-bit PCM Base64 WebSocket endpoint.
- `POST /api/v1/webhooks/gupshup/status` — Gupshup V2 WhatsApp delivery status webhook (`enqueued`, `sent`, `delivered`, `read`, `failed`).

## Health Checks

- `GET /health` — Liveness probe.
- `GET /health/ready` — Readiness probe verifying PostgreSQL and Redis connectivity.
