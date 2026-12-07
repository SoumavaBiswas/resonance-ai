# Setup & Execution Guide

## 1. Quick Start with Docker Compose (Recommended)

1. Copy the environment template:
   ```bash
   cp .env.example .env
   ```
2. Start the entire stack (PostgreSQL, Redis, FastAPI Backend + Alembic migrations, Celery Worker, Celery Beat, and React/Nginx Frontend):
   ```bash
   docker compose up --build
   ```
3. Open the application:
   - **SaaS Dashboard**: http://localhost:3000
   - **FastAPI Docs (Swagger)**: http://localhost:8000/docs
   - **Health Check**: http://localhost:8000/health/ready

By default, `DEMO_MODE=true` and `LLM_PROVIDER=mock` are enabled, so the entire platform runs independently with realistic seeded data and zero paid API keys.

## 2. Local Development (Without Docker)

### Backend
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Ensure PostgreSQL and Redis are running locally, then:
alembic upgrade head
uvicorn app.main:app --reload --port 8000

# In separate terminals (for background workers):
celery -A app.workers.celery_app worker --loglevel=info
celery -A app.workers.celery_app beat --loglevel=info
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```
Open http://localhost:5173 (Vite proxies `/api` to `localhost:8000`).

## 3. Running Automated Tests

### Backend (Unit, Integration, and E2E)
```bash
cd backend
.venv/bin/pytest -v
```

### Frontend (Vitest + React Testing Library)
```bash
cd frontend
npm test
```

## 4. Environment Variable Reference

| Variable | Default | Description |
|---|---|---|
| `ENVIRONMENT` | `development` | `development`, `staging`, `production`, or `test` |
| `JWT_SECRET_KEY` | dev secret | Strong random key for signing JWTs |
| `ALLOW_DEMO_AUTH` | `true` | Enables `/api/v1/auth/demo-session` for local/demo UI |
| `DATABASE_URL` | `postgresql+asyncpg://...` | Async PostgreSQL connection string |
| `SYNC_DATABASE_URL` | `postgresql+psycopg://...` | Sync PostgreSQL string for Alembic & Celery |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis URL for rate limiting |
| `CELERY_BROKER_URL` | `redis://localhost:6379/1` | Celery broker URL |
| `DEMO_MODE` | `true` | Enables mock adapters by default |
| `LLM_PROVIDER` | `mock` | `mock`, `openai`, `gemini`, or `mistral` |
| `OPENAI_API_KEY` | `""` | Backend-only OpenAI key (LLM + Whisper + TTS) |
| `GEMINI_API_KEY` | `""` | Backend-only Google Gemini API key |
| `MISTRAL_API_KEY` | `""` | Backend-only Mistral AI API key |
| `TELEPHONY_PROVIDER` | `mock` | `mock` or `exotel` |
| `WHATSAPP_PROVIDER` | `mock` | `mock` or `gupshup` |
| `STT_PROVIDER` | `mock` | `mock` or `whisper` |
| `TTS_PROVIDER` | `mock` | `mock` or `openai` |
| `EXOTEL_ACCOUNT_SID` | `""` | Exotel Account SID |
| `EXOTEL_API_KEY` | `""` | Exotel API Key |
| `EXOTEL_API_TOKEN` | `""` | Exotel API Token |
| `EXOTEL_CALLER_ID` | `""` | Exotel virtual ExoPhone number |
| `PUBLIC_BASE_URL` | `http://localhost:8000` | Public HTTPS URL for Exotel status callbacks |
| `PUBLIC_WS_URL` | `ws://localhost:8000` | Public WSS URL for Exotel AgentStream |
| `GUPSHUP_API_KEY` | `""` | Gupshup WhatsApp API key |
| `GUPSHUP_APP_NAME` | `""` | Gupshup WABA App Name |
| `GUPSHUP_SOURCE_NUMBER` | `""` | Registered WhatsApp business sender number |
| `GUPSHUP_TEMPLATE_ID` | `""` | Approved Gupshup template ID |
| `REVIEW_ELIGIBILITY_MIN_SCORE` | `4` | Minimum satisfaction score (1–5) for review link |
| `RECORDING_RETENTION_DAYS` | `30` | Recording retention window |
