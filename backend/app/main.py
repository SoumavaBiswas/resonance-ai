"""FastAPI application entrypoint."""

from contextlib import asynccontextmanager
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import api_router
from app.api.routes.health import router as health_router
from app.core.config import get_settings
from app.core.database import get_async_session_factory
from app.core.exceptions import AppError
from app.core.logging import configure_logging, correlation_id_ctx, get_logger
from app.services.seed_service import seed_demo_data_if_empty

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    configure_logging(
        settings.log_level,
        json_logs=settings.environment not in {"development", "test"},
    )
    logger.info(
        "starting_application",
        environment=settings.environment,
        demo_mode=settings.demo_mode,
        llm_provider=settings.llm_provider,
    )
    if settings.demo_mode and settings.environment != "test":
        try:
            factory = get_async_session_factory()
            async with factory() as db:
                seeded = await seed_demo_data_if_empty(db)
                if seeded:
                    logger.info("demo_data_seeded", count=seeded)
        except Exception as exc:
            logger.warning("demo_seed_skipped", error=str(exc))
    yield
    logger.info("shutting_down_application")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description="AI-Powered Outbound Customer Feedback Voice Agent Platform",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def correlation_id_middleware(request: Request, call_next):
        cid = request.headers.get("X-Correlation-ID") or uuid.uuid4().hex
        token = correlation_id_ctx.set(cid)
        try:
            response = await call_next(request)
            response.headers["X-Correlation-ID"] = cid
            return response
        finally:
            correlation_id_ctx.reset(token)

    @app.exception_handler(AppError)
    async def app_error_handler(_request: Request, exc: AppError):
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.error_code,
                    "message": exc.message,
                    "details": exc.details,
                }
            },
        )

    app.include_router(health_router)
    app.include_router(api_router, prefix=settings.api_v1_prefix)
    return app


app = create_app()
