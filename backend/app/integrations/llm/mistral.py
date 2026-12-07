"""Mistral AI LLM provider adapter."""

import time
from typing import Any

import httpx

from app.integrations.llm.base import (
    BaseLLMProvider,
    LLMMessage,
    LLMProviderConfig,
    LLMProviderError,
    LLMResult,
    RetryableLLMError,
    extract_json_object,
)


class MistralLLMProvider(BaseLLMProvider):
    """Adapter for Mistral Chat Completions API (mistral-small-latest, etc.)."""

    provider_name = "mistral"
    ENDPOINT = "https://api.mistral.ai/v1/chat/completions"

    def __init__(
        self,
        config: LLMProviderConfig,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        super().__init__(config)
        if not config.api_key:
            raise LLMProviderError("mistral", "MISTRAL_API_KEY is not configured")
        self._transport = transport

    async def _invoke_raw(
        self,
        messages: list[LLMMessage],
        *,
        json_schema: dict[str, Any] | None = None,
    ) -> LLMResult:
        started = time.perf_counter()
        payload: dict[str, Any] = {
            "model": self.config.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": self.config.temperature,
            "max_tokens": self.config.max_tokens,
        }
        if json_schema is not None:
            payload["response_format"] = {"type": "json_object"}

        headers = {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
        }

        try:
            async with httpx.AsyncClient(
                timeout=float(self.config.timeout_seconds),
                transport=self._transport,
            ) as client:
                resp = await client.post(self.ENDPOINT, headers=headers, json=payload)
        except (httpx.TimeoutException, httpx.ConnectError, httpx.NetworkError) as exc:
            raise RetryableLLMError("mistral", f"Transient network/timeout error: {exc}") from exc

        if resp.status_code in {429, 500, 502, 503, 504}:
            raise RetryableLLMError("mistral", f"Mistral transient HTTP {resp.status_code}: {resp.text}")
        if resp.status_code >= 400:
            raise LLMProviderError("mistral", f"Mistral HTTP {resp.status_code}: {resp.text}")

        data = resp.json()
        latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
        choices = data.get("choices") or []
        content = choices[0]["message"]["content"] if choices else ""
        usage = data.get("usage") or {}
        prompt_tokens = int(usage.get("prompt_tokens", 0))
        completion_tokens = int(usage.get("completion_tokens", 0))
        total_tokens = int(usage.get("total_tokens", prompt_tokens + completion_tokens))
        parsed = extract_json_object(content) if json_schema is not None and content else None

        return LLMResult(
            content=content,
            provider="mistral",
            model=data.get("model", self.config.model),
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            latency_ms=latency_ms,
            parsed_json=parsed,
        )
