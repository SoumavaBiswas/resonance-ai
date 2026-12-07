# AI-Powered Customer Feedback Voice Agent

A standalone hospitality AI platform that automates post-stay customer feedback collection via AI-powered outbound voice calls, extracts structured sentiment and category insights, and triggers automated WhatsApp review requests for eligible guests.

## Core Workflow

**Add Guest → Initiate Call → AI Conversation → Feedback Analysis → WhatsApp Review Link (if eligible)**

## Quick Start (Docker Compose)

```bash
cp .env.example .env
docker compose up --build
```

- **Dashboard**: http://localhost:3000
- **API Docs (Swagger)**: http://localhost:8000/docs
- **Readiness Probe**: http://localhost:8000/health/ready

## Documentation

- [Architecture & Sequence Diagrams](docs/architecture.md)
- [Database Design & ER Diagram](docs/database-design.md)
- [API Documentation](docs/api-documentation.md)
- [Setup & Environment Reference](docs/setup.md)
- [Demo Walkthrough](docs/demo-walkthrough.md)
- [External Integrations & Known Limitations](docs/integrations.md)
