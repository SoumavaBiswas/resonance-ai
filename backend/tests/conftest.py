"""Shared pytest fixtures using an isolated in-memory async SQLite database."""

from collections.abc import AsyncGenerator
import os

import httpx
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

os.environ["ENVIRONMENT"] = "test"
os.environ["DEMO_MODE"] = "true"
os.environ["LLM_PROVIDER"] = "mock"
os.environ["ALLOW_DEMO_AUTH"] = "true"

from app.core.config import Settings, get_settings
from app.core.database import Base, get_db, reset_engine_caches
from app.core.security import create_access_token
from app.main import create_app
import app.models  # noqa: F401


@pytest.fixture
def test_settings() -> Settings:
    get_settings.cache_clear()
    return get_settings()


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        yield session

    await engine.dispose()
    reset_engine_caches()


@pytest_asyncio.fixture
async def api_client(db_session: AsyncSession, test_settings: Settings):
    app = create_app()

    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client


@pytest.fixture
def admin_headers(test_settings: Settings) -> dict[str, str]:
    token = create_access_token(
        email="admin@feedbackai.local",
        role="admin",
        name="Test Admin",
        settings=test_settings,
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def operator_headers(test_settings: Settings) -> dict[str, str]:
    token = create_access_token(
        email="operator@feedbackai.local",
        role="operator",
        name="Test Operator",
        settings=test_settings,
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def viewer_headers(test_settings: Settings) -> dict[str, str]:
    token = create_access_token(
        email="viewer@feedbackai.local",
        role="viewer",
        name="Test Viewer",
        settings=test_settings,
    )
    return {"Authorization": f"Bearer {token}"}
