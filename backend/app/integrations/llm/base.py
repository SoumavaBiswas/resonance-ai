"""Provider-independent LLM abstraction, normalization, retries, and telemetry."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import json
import re
import time
from typing import Any, Literal, TypeVar

from pydantic import BaseModel, ValidationError as PydanticValidationError
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.core.exceptions import ExternalIntegrationError

T = TypeVar("T", bound=BaseModel)


class LLMProviderError(ExternalIntegrationError):
    """Normalized exception raised by LLM adapters."""

    def __init__(self, provider: str, message: str, *, retryable: bool = False) -> None:
        super().__init__(
            f"[{provider}] {message}",
            error_code="LLM_PROVIDER_ERROR",
            details={"provider": provider, "retryable": retryable},
        )
        self.provider = provider
        self.retryable = retryable


class RetryableLLMError(LLMProviderError):
    """Transient LLM error eligible for exponential backoff retry."""

    def __init__(self, provider: str, message: str) -> None:
        super().__init__(provider, message, retryable=True)


@dataclass(frozen=True)
class LLMMessage:
    role: Literal["system", "user", "assistant"]
    content: str


@dataclass(frozen=True)
class LLMProviderConfig:
    provider: Literal["openai", "gemini", "mistral", "mock"]
    model: str
    temperature: float = 0.4
    max_tokens: int = 1024
    timeout_seconds: int = 30
    api_key: str = ""


@dataclass
class LLMResult:
    content: str
    provider: str
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    latency_ms: float = 0.0
    parsed_json: dict[str, Any] | None = field(default=None)


def extract_json_object(raw_text: str) -> dict[str, Any]:
    """Extract JSON object from raw LLM response text (handles fenced code blocks)."""
    text = raw_text.strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fenced:
        text = fenced.group(1)
    else:
        brace_match = re.search(r"(\{.*\})", text, re.DOTALL)
        if brace_match:
            text = brace_match.group(1)
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("Expected JSON object from LLM")
    return data


class BaseLLMProvider(ABC):
    """Abstract base class for OpenAI, Gemini, Mistral, and Mock LLM providers."""

    provider_name: str = "base"

    def __init__(self, config: LLMProviderConfig) -> None:
        self.config = config

    @abstractmethod
    async def _invoke_raw(
        self,
        messages: list[LLMMessage],
        *,
        json_schema: dict[str, Any] | None = None,
    ) -> LLMResult:
        """Execute a single raw provider API call."""

    async def generate(
        self,
        messages: list[LLMMessage],
        *,
        json_schema: dict[str, Any] | None = None,
    ) -> LLMResult:
        """Generate response with automatic retry on transient provider failures."""

        @retry(
            retry=retry_if_exception_type(RetryableLLMError),
            stop=stop_after_attempt(3),
            wait=wait_exponential(multiplier=0.5, min=0.5, max=4.0),
            reraise=True,
        )
        async def _call_with_retry() -> LLMResult:
            started = time.perf_counter()
            result = await self._invoke_raw(messages, json_schema=json_schema)
            if result.latency_ms <= 0:
                result.latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
            return result

        return await _call_with_retry()

    async def generate_structured(
        self,
        messages: list[LLMMessage],
        schema_model: type[T],
    ) -> tuple[T, LLMResult]:
        """Generate and validate structured output against a Pydantic v2 model."""
        schema = schema_model.model_json_schema()
        result = await self.generate(messages, json_schema=schema)
        try:
            payload = result.parsed_json or extract_json_object(result.content)
            validated = schema_model.model_validate(payload)
            result.parsed_json = validated.model_dump()
            return validated, result
        except (json.JSONDecodeError, ValueError, PydanticValidationError) as exc:
            raise LLMProviderError(
                self.provider_name,
                f"Structured output validation failed: {exc}",
            ) from exc
