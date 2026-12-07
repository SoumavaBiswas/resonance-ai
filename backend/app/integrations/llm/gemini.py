"""Google Gemini LLM provider adapter via Gemini Generative Language REST API."""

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


class GeminiLLMProvider(BaseLLMProvider):
    """Adapter for Google Gemini models (gemini-2.5-flash, etc.)."""

    provider_name = "gemini"
    BASE_URL = "https://generativelanguage.googleapis.com/v1beta"

    def __init__(
        self,
        config: LLMProviderConfig,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        super().__init__(config)
        if not config.api_key:
            raise LLMProviderError("gemini", "GEMINI_API_KEY is not configured")
        self._transport = transport

    async def _invoke_raw(
        self,
        messages: list[LLMMessage],
        *,
        json_schema: dict[str, Any] | None = None,
    ) -> LLMResult:
        started = time.perf_counter()
        system_parts = [m.content for m in messages if m.role == "system"]
        contents = [
            {
                "role": "model" if m.role == "assistant" else "user",
                "parts": [{"text": m.content}],
            }
            for m in messages
            if m.role != "system"
        ]
        if not contents:
            contents = [{"role": "user", "parts": [{"text": "Continue."}]}]

        generation_config: dict[str, Any] = {
            "temperature": self.config.temperature,
            "maxOutputTokens": self.config.max_tokens,
        }
        if json_schema is not None:
            generation_config["responseMimeType"] = "application/json"

        payload: dict[str, Any] = {
            "contents": contents,
            "generationConfig": generation_config,
        }
        if system_parts:
            payload["systemInstruction"] = {"parts": [{"text": "\n\n".join(system_parts)}]}

        url = f"{self.BASE_URL}/models/{self.config.model}:generateContent"
        try:
            async with httpx.AsyncClient(
                timeout=float(self.config.timeout_seconds),
                transport=self._transport,
            ) as client:
                resp = await client.post(
                    url,
                    params={"key": self.config.api_key},
                    json=payload,
                )
        except (httpx.TimeoutException, httpx.ConnectError, httpx.NetworkError) as exc:
            raise RetryableLLMError("gemini", f"Transient network/timeout error: {exc}") from exc

        if resp.status_code in {429, 500, 502, 503, 504}:
            raise RetryableLLMError("gemini", f"Gemini transient HTTP {resp.status_code}: {resp.text}")
        if resp.status_code >= 400:
            raise LLMProviderError("gemini", f"Gemini HTTP {resp.status_code}: {resp.text}")

        data = resp.json()
        latency_ms = round((time.perf_counter() - started) * 1000.0, 2)

        candidates = data.get("candidates") or []
        text = ""
        if candidates:
            parts = candidates[0].get("content", {}).get("parts", [])
            text = "".join(p.get("text", "") for p in parts)

        usage = data.get("usageMetadata") or {}
        prompt_tokens = int(usage.get("promptTokenCount", 0))
        completion_tokens = int(usage.get("candidatesTokenCount", 0))
        total_tokens = int(usage.get("totalTokenCount", prompt_tokens + completion_tokens))

        parsed = extract_json_object(text) if json_schema is not None and text else None
        return LLMResult(
            content=text,
            provider="gemini",
            model=self.config.model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            latency_ms=latency_ms,
            parsed_json=parsed,
        )
