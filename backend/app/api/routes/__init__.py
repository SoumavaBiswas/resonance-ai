"""API v1 router registration."""

from fastapi import APIRouter

from app.api.routes import analytics, auth, calls, config, feedback, webhooks

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(calls.router)
api_router.include_router(feedback.router)
api_router.include_router(analytics.router)
api_router.include_router(config.router)
api_router.include_router(webhooks.router)
