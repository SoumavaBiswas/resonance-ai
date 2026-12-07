"""LLM and Integration configuration endpoints (admin-protected mutations)."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AdminOnly, AnyAuthenticatedUser, enforce_rate_limit
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.logging import correlation_id_ctx
from app.models.entities import AuditLog
from app.schemas import (
    IntegrationsConfigOut,
    IntegrationsConfigUpdate,
    LLMConfigOut,
    LLMConfigUpdate,
)
from app.services.config_service import (
    get_integrations_config,
    get_llm_config,
    update_integrations_config,
    update_llm_config,
)

router = APIRouter(
    prefix="/config",
    tags=["Configuration"],
    dependencies=[Depends(enforce_rate_limit)],
)


@router.get("/llm", response_model=LLMConfigOut)
async def read_llm_config(
    user: AnyAuthenticatedUser,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> LLMConfigOut:
    return await get_llm_config(db, settings)


@router.put("/llm", response_model=LLMConfigOut)
async def write_llm_config(
    payload: LLMConfigUpdate,
    user: AdminOnly,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> LLMConfigOut:
    db.add(
        AuditLog(
            actor_email=user.email,
            actor_role=user.role,
            action="LLM_CONFIG_UPDATED",
            resource_type="config",
            resource_id="llm_config",
            details={"provider": payload.provider},
            correlation_id=correlation_id_ctx.get(),
        )
    )
    return await update_llm_config(db, payload, settings)


@router.get("/integrations", response_model=IntegrationsConfigOut)
async def read_integrations_config(
    user: AnyAuthenticatedUser,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> IntegrationsConfigOut:
    return await get_integrations_config(db, settings)


@router.put("/integrations", response_model=IntegrationsConfigOut)
async def write_integrations_config(
    payload: IntegrationsConfigUpdate,
    user: AdminOnly,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> IntegrationsConfigOut:
    db.add(
        AuditLog(
            actor_email=user.email,
            actor_role=user.role,
            action="INTEGRATIONS_CONFIG_UPDATED",
            resource_type="config",
            resource_id="integrations_config",
            details=payload.model_dump(exclude_none=True),
            correlation_id=correlation_id_ctx.get(),
        )
    )
    return await update_integrations_config(db, payload, settings)
