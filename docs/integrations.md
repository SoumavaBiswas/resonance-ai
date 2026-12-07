# External Integrations & Known Limitations

## 1. Exotel Telephony Integration (`ExotelAdapter`)

### Real-Time Voice Architecture Findings
Exotel supports two outbound voice AI integration patterns:
1. **Exotel Connect Voice AI API (`/v1/Accounts/{AccountSid}/Calls/connect.json`) with `AgentStream` bidirectional WebSockets**:
   - Initiates an outbound PSTN call (`From` = guest E.164 phone, `CallerId` = ExoPhone) and connects the answered call directly to `wss://<PUBLIC_WS_URL>/api/v1/webhooks/exotel/stream?call_id=<uuid>&sample-rate=8000` with `StreamType=bidirectional`.
   - Audio frames over WebSocket use JSON envelopes (`connected`, `start`, `media`, `dtmf`, `mark`, `clear`, `stop`) carrying Base64-encoded 16-bit mono little-endian linear PCM (`slin`) in chunk sizes that are strict multiples of 320 bytes.
   - Terminal call state and `RecordingUrl` arrive asynchronously at `POST /api/v1/webhooks/exotel/status`.
2. **Flow Builder / Voicebot Applet (`EXOTEL_APP_ID`)**:
   - Triggers an App Bazaar flow and falls back to `POST /api/v1/webhooks/exotel/audio` for turn-based audio/transcript webhooks if WebSocket streaming is not attached to the flow.

### Setup Steps
1. Set `EXOTEL_ACCOUNT_SID`, `EXOTEL_API_KEY`, `EXOTEL_API_TOKEN`, `EXOTEL_CALLER_ID`, and `EXOTEL_SUBDOMAIN` (`api.in.exotel.com` or `api.exotel.com`).
2. Expose your backend over HTTPS/WSS (`PUBLIC_BASE_URL` and `PUBLIC_WS_URL`).
3. Set `EXOTEL_WEBHOOK_SECRET` for HMAC verification and configure it in your webhook URLs if desired (`?token=<secret>` or `X-Exotel-Signature`).
4. In the **Configuration** UI, switch **Demo Simulation Mode** off and select `Exotel`, `OpenAI Whisper`, and `OpenAI TTS`.

## 2. Gupshup WhatsApp Integration (`GupshupAdapter`)

1. Uses `POST https://api.gupshup.io/wa/api/v1/template/msg` when `GUPSHUP_TEMPLATE_ID` is configured (recommended for business-initiated WhatsApp templates) or `/wa/api/v1/msg` for session messages.
2. Configure `GUPSHUP_API_KEY`, `GUPSHUP_APP_NAME`, `GUPSHUP_SOURCE_NUMBER`, and an approved `GUPSHUP_TEMPLATE_ID` with 2 variables (`{{1}}` = Guest Name, `{{2}}` = Review URL).
3. In Gupshup Console → **App > Integration > Webhooks**, point **Delivery Events** to `POST <PUBLIC_BASE_URL>/api/v1/webhooks/gupshup/status` to receive V2 DLR updates (`enqueued`, `sent`, `delivered`, `read`, `failed`).

## 3. LLM Providers (`OpenAI`, `Gemini`, `Mistral`)

- Set `OPENAI_API_KEY`, `GEMINI_API_KEY`, or `MISTRAL_API_KEY` in `.env` (never exposed to the frontend).
- Switch active providers live in the **Configuration** tab or via `PUT /api/v1/config/llm`.

## 4. Known Limitations

1. **Live Exotel & Gupshup Verification**: Live PSTN calling via Exotel and live WhatsApp delivery via Gupshup were implemented against verified Exotel AgentStream and Gupshup V2 specifications and tested with mocked HTTP transports; end-to-end live PSTN/WhatsApp calls require valid merchant accounts, KYC-approved ExoPhones, and public HTTPS/WSS endpoints.
2. **Real-Time Audio Buffering / VAD**: The `AgentStream` WebSocket handler buffers incoming 16-bit PCM frames to a fixed byte threshold (~1.6s) before running Whisper STT rather than using a neural VAD (e.g., Silero VAD). For production low-latency PSTN barge-in, adding Silero VAD + `clear` frame emission on speech onset is recommended.
3. **OpenAI PCM Sample Rate Resampling**: `OpenAITTSAdapter` emits 24kHz PCM by default. If configuring Exotel at `8000` Hz, either pass `sample-rate=24000` in the Exotel `StreamUrl` (supported by Exotel HD Audio) or add an `audioop`/scipy resampler to 8kHz.
4. **Authentication Store**: Built-in user accounts (`admin`, `operator`, `viewer`) are configuration-backed for standalone simplicity; for multi-user enterprise deployments, back user accounts with a `users` table or OIDC/SSO provider.
