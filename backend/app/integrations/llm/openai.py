"""OpenAI LLM provider adapter."""

import time
from typing import Any

import openai
from openai import AsyncOpenAI

from app.integrations.llm.base import (
    BaseLLMProvider,
    LLMMessage,
    LLMProviderConfig,
    LLMProviderError,
    LLMResult,
    RetryableLLMError,
    extract_json_object,
)


class OpenAILLMProvider(BaseLLMProvider):
    """Adapter for OpenAI Chat Completions API (gpt-4.1-mini, gpt-4o-mini, etc.)."""

    provider_name = "openai"

    def __init__(self, config: LLMProviderConfig) -> None:
        super().__init__(config)
        if not config.api_key:
            raise LLMProviderError("openai", "OPENAI_API_KEY is not configured")
        self._client = AsyncOpenAI(
            api_key=config.api_key,
            timeout=float(config.timeout_seconds),
            max_retries=0,  # retries handled uniformly by BaseLLMProvider
        )

    async def _invoke_raw(
        self,
        messages: list[LLMMessage],
        *,
        json_schema: dict[str, Any] | None = None,
    ) -> LLMResult:
        started = time.perf_counter()
        formatted = [{"role": m.role, "content": m.content} for m in messages]
        kwargs: dict[str, Any] = {
            "model": self.config.model,
            "messages": formatted,
            "temperature": self.config.temperature,
            "max_tokens": self.config.max_tokens,
        }
        if json_schema is not None:
            kwargs["response_format"] = {"type": "json_object"}

        try:
            response = await self._client.chat.completions.create(**kwargs)
        except (openai.APITimeoutError, openai.APIConnectionError, openai.RateLimitError) as exc:
            raise RetryableLLMError("openai", f"Transient OpenAI error: {exc}") from exc
        except openai.APIStatusError as exc:
            if exc.status_code >= 500:
                raise RetryableLLMError("openai", f"OpenAI server error ({exc.status_code})") from exc
            raise LLMProviderError("openai", f"OpenAI API error ({exc.status_code}): {exc.message}") from exc
        except openai.OpenAIError as exc:
            raise LLMProviderError("openai", f"OpenAI error: {exc}") from exc

        latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
        content = response.choices[0].message.content or ""
        usage = response.usage
        parsed = extract_json_object(content) if json_schema is not None and content else None
        return LLMResult(
            content=content,
            provider="openai",
            model=response.model or self.config.model,
            prompt_tokens=usage.prompt_tokens if usage else 0,
            completion_tokens=usage.completion_tokens if usage else 0,
            total_tokens=usage.total_tokens if usage else 0,
            latency_ms=latency_ms,
            parsed_json=parsed,
        )
