"""Runtime LLM & Integration configuration service backed by SystemConfig table."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.models.entities import SystemConfig
from app.schemas import (
    IntegrationsConfigOut,
    IntegrationsConfigUpdate,
    LLMConfigOut,
    LLMConfigUpdate,
    ProviderModelConfig,
)

LLM_CONFIG_KEY = "llm_config"
INTEGRATIONS_CONFIG_KEY = "integrations_config"


def default_llm_config_dict(settings: Settings) -> dict:
    return {
        "provider": settings.llm_provider,
        "openai": {
            "model": settings.openai_model,
            "temperature": settings.llm_temperature,
            "max_tokens": settings.llm_max_tokens,
        },
        "gemini": {
            "model": settings.gemini_model,
            "temperature": settings.llm_temperature,
            "max_tokens": settings.llm_max_tokens,
        },
        "mistral": {
            "model": settings.mistral_model,
            "temperature": settings.llm_temperature,
            "max_tokens": settings.llm_max_tokens,
        },
        "mock": {
            "model": "mock-hospitality-v1",
            "temperature": 0.3,
            "max_tokens": 1024,
        },
    }


def default_integrations_config_dict(settings: Settings) -> dict:
    return {
        "demo_mode": settings.demo_mode,
        "telephony_provider": settings.telephony_provider,
        "whatsapp_provider": settings.whatsapp_provider,
        "stt_provider": settings.stt_provider,
        "tts_provider": settings.tts_provider,
        "review_eligibility_min_score": settings.review_eligibility_min_score,
        "default_review_url": settings.default_review_url,
        "recording_retention_days": settings.recording_retention_days,
    }


async def get_llm_config_dict(db: AsyncSession, settings: Settings | None = None) -> dict:
    cfg = settings or get_settings()
    base = default_llm_config_dict(cfg)
    row = (
        await db.execute(select(SystemConfig).where(SystemConfig.key == LLM_CONFIG_KEY))
    ).scalar_one_or_none()
    if row and isinstance(row.value, dict):
        for k, v in row.value.items():
            if isinstance(v, dict) and isinstance(base.get(k), dict):
                base[k] = {**base[k], **v}
            else:
                base[k] = v
    return base


async def get_llm_config(db: AsyncSession, settings: Settings | None = None) -> LLMConfigOut:
    cfg = settings or get_settings()
    raw = await get_llm_config_dict(db, cfg)
    return LLMConfigOut(
        provider=raw["provider"],
        openai=ProviderModelConfig(**raw["openai"]),
        gemini=ProviderModelConfig(**raw["gemini"]),
        mistral=ProviderModelConfig(**raw["mistral"]),
        mock=ProviderModelConfig(**raw["mock"]),
        configured_keys={
            "openai": cfg.is_openai_configured,
            "gemini": cfg.is_gemini_configured,
            "mistral": cfg.is_mistral_configured,
            "mock": True,
        },
    )


async def update_llm_config(
    db: AsyncSession, payload: LLMConfigUpdate, settings: Settings | None = None
) -> LLMConfigOut:
    cfg = settings or get_settings()
    current = await get_llm_config_dict(db, cfg)
    current["provider"] = payload.provider
    for pname in ("openai", "gemini", "mistral"):
        p_val = getattr(payload, pname)
        if p_val is not None:
            current[pname] = p_val.model_dump()

    row = (
        await db.execute(select(SystemConfig).where(SystemConfig.key == LLM_CONFIG_KEY))
    ).scalar_one_or_none()
    if row is None:
        db.add(SystemConfig(key=LLM_CONFIG_KEY, value=current))
    else:
        row.value = current
    await db.commit()
    return await get_llm_config(db, cfg)


async def get_integrations_config_dict(db: AsyncSession, settings: Settings | None = None) -> dict:
    cfg = settings or get_settings()
    base = default_integrations_config_dict(cfg)
    row = (
        await db.execute(select(SystemConfig).where(SystemConfig.key == INTEGRATIONS_CONFIG_KEY))
    ).scalar_one_or_none()
    if row and isinstance(row.value, dict):
        base.update(row.value)
    return base


async def get_integrations_config(
    db: AsyncSession, settings: Settings | None = None
) -> IntegrationsConfigOut:
    cfg = settings or get_settings()
    raw = await get_integrations_config_dict(db, cfg)
    return IntegrationsConfigOut(
        **raw,
        configured_integrations={
            "exotel": cfg.is_exotel_configured,
            "gupshup": cfg.is_gupshup_configured,
            "openai_speech": cfg.is_openai_configured,
            "mock": True,
        },
    )


async def update_integrations_config(
    db: AsyncSession,
    payload: IntegrationsConfigUpdate,
    settings: Settings | None = None,
) -> IntegrationsConfigOut:
    cfg = settings or get_settings()
    current = await get_integrations_config_dict(db, cfg)
    updates = payload.model_dump(exclude_none=True)
    current.update(updates)

    row = (
        await db.execute(select(SystemConfig).where(SystemConfig.key == INTEGRATIONS_CONFIG_KEY))
    ).scalar_one_or_none()
    if row is None:
        db.add(SystemConfig(key=INTEGRATIONS_CONFIG_KEY, value=current))
    else:
        row.value = current
    await db.commit()
    return await get_integrations_config(db, cfg)
