"""Factory for instantiating configured LLM provider adapters."""

from dataclasses import dataclass

from app.core.config import Settings, get_settings
from app.integrations.llm.base import BaseLLMProvider, LLMProviderConfig
from app.integrations.llm.gemini import GeminiLLMProvider
from app.integrations.llm.mistral import MistralLLMProvider
from app.integrations.llm.mock import MockLLMProvider
from app.integrations.llm.openai import OpenAILLMProvider


@dataclass(frozen=True)
class RuntimeLLMSelection:
    provider: str
    model: str
    temperature: float
    max_tokens: int


class LLMProviderFactory:
    """Create a BaseLLMProvider from Settings and optional runtime config overrides."""

    @staticmethod
    def build(
        settings: Settings | None = None,
        override: dict | None = None,
    ) -> BaseLLMProvider:
        cfg = settings or get_settings()
        active_provider = (override or {}).get("provider", cfg.llm_provider)

        provider_block = (override or {}).get(active_provider, {})
        temperature = float(
            provider_block.get("temperature", cfg.llm_temperature)
        )
        max_tokens = int(
            provider_block.get("max_tokens", cfg.llm_max_tokens)
        )

        if active_provider == "openai" and cfg.openai_api_key:
            model = provider_block.get("model", cfg.openai_model)
            return OpenAILLMProvider(
                LLMProviderConfig(
                    provider="openai",
                    model=model,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    timeout_seconds=cfg.llm_timeout_seconds,
                    api_key=cfg.openai_api_key,
                )
            )
        if active_provider == "gemini" and cfg.gemini_api_key:
            model = provider_block.get("model", cfg.gemini_model)
            return GeminiLLMProvider(
                LLMProviderConfig(
                    provider="gemini",
                    model=model,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    timeout_seconds=cfg.llm_timeout_seconds,
                    api_key=cfg.gemini_api_key,
                )
            )
        if active_provider == "mistral" and cfg.mistral_api_key:
            model = provider_block.get("model", cfg.mistral_model)
            return MistralLLMProvider(
                LLMProviderConfig(
                    provider="mistral",
                    model=model,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    timeout_seconds=cfg.llm_timeout_seconds,
                    api_key=cfg.mistral_api_key,
                )
            )

        if active_provider in {"openai", "gemini", "mistral"}:
            # Fail closed with clear config error if explicitly selected without key,
            # unless demo_mode is active and caller uses mock.
            if not cfg.demo_mode:
                model_map = {
                    "openai": cfg.openai_model,
                    "gemini": cfg.gemini_model,
                    "mistral": cfg.mistral_model,
                }
                cls_map = {
                    "openai": OpenAILLMProvider,
                    "gemini": GeminiLLMProvider,
                    "mistral": MistralLLMProvider,
                }
                return cls_map[active_provider](
                    LLMProviderConfig(
                        provider=active_provider,
                        model=provider_block.get("model", model_map[active_provider]),
                        temperature=temperature,
                        max_tokens=max_tokens,
                        timeout_seconds=cfg.llm_timeout_seconds,
                        api_key="",
                    )
                )

        return MockLLMProvider(
            LLMProviderConfig(
                provider="mock",
                model="mock-hospitality-v1",
                temperature=temperature,
                max_tokens=max_tokens,
            )
        )
