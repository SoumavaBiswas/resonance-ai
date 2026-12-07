"""Text-to-Speech (TTS) abstractions and OpenAI TTS + Mock adapters."""

from abc import ABC, abstractmethod
from dataclasses import dataclass

import openai
from openai import AsyncOpenAI
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.core.config import Settings, get_settings
from app.core.exceptions import ExternalIntegrationError


class TTSError(ExternalIntegrationError):
    """Text-to-speech synthesis failure."""

    def __init__(self, message: str, *, retryable: bool = False) -> None:
        super().__init__(
            message,
            error_code="TTS_ERROR",
            details={"retryable": retryable},
        )
        self.retryable = retryable


class RetryableTTSError(TTSError):
    def __init__(self, message: str) -> None:
        super().__init__(message, retryable=True)


@dataclass(frozen=True)
class TTSResult:
    audio_bytes: bytes
    audio_format: str  # "pcm" | "mp3" | "wav"
    sample_rate: int
    duration_ms: int


def pad_pcm_to_frame_multiple(pcm_bytes: bytes, frame_multiple: int = 320) -> bytes:
    """Pad 16-bit PCM bytes to a strict multiple of 320 bytes (Exotel AgentStream requirement)."""
    remainder = len(pcm_bytes) % frame_multiple
    if remainder == 0:
        return pcm_bytes
    return pcm_bytes + (b"\x00" * (frame_multiple - remainder))


class BaseTTSAdapter(ABC):
    """Replaceable Text-to-Speech interface."""

    @abstractmethod
    async def synthesize(
        self,
        text: str,
        *,
        voice: str | None = None,
        audio_format: str = "pcm",
        sample_rate: int = 8000,
    ) -> TTSResult:
        """Convert assistant text into speech audio bytes."""


class OpenAITTSAdapter(BaseTTSAdapter):
    """OpenAI TTS adapter supporting PCM and MP3 synthesis."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "tts-1",
        default_voice: str = "nova",
        timeout_seconds: int = 30,
    ) -> None:
        if not api_key:
            raise TTSError("OPENAI_API_KEY is required for OpenAITTSAdapter")
        self.model = model
        self.default_voice = default_voice
        self._client = AsyncOpenAI(
            api_key=api_key,
            timeout=float(timeout_seconds),
            max_retries=0,
        )

    async def synthesize(
        self,
        text: str,
        *,
        voice: str | None = None,
        audio_format: str = "pcm",
        sample_rate: int = 8000,
    ) -> TTSResult:
        target_format = "pcm" if audio_format in {"pcm", "slin", "raw"} else "mp3"

        @retry(
            retry=retry_if_exception_type(RetryableTTSError),
            stop=stop_after_attempt(3),
            wait=wait_exponential(multiplier=0.5, min=0.5, max=3.0),
            reraise=True,
        )
        async def _call_tts() -> TTSResult:
            try:
                resp = await self._client.audio.speech.create(
                    model=self.model,
                    voice=voice or self.default_voice,
                    input=text,
                    response_format=target_format,
                )
                raw = resp.content
            except (openai.APITimeoutError, openai.APIConnectionError, openai.RateLimitError) as exc:
                raise RetryableTTSError(f"Transient OpenAI TTS error: {exc}") from exc
            except openai.APIStatusError as exc:
                if exc.status_code >= 500:
                    raise RetryableTTSError(f"OpenAI TTS server error ({exc.status_code})") from exc
                raise TTSError(f"OpenAI TTS error ({exc.status_code}): {exc.message}") from exc
            except openai.OpenAIError as exc:
                raise TTSError(f"OpenAI TTS failure: {exc}") from exc

            if target_format == "pcm":
                raw = pad_pcm_to_frame_multiple(raw, 320)
                # OpenAI PCM output is 24kHz 16-bit mono
                duration_ms = max(200, int((len(raw) / (24000 * 2)) * 1000))
                return TTSResult(
                    audio_bytes=raw,
                    audio_format="pcm",
                    sample_rate=24000,
                    duration_ms=duration_ms,
                )
            duration_ms = max(400, len(text) * 55)
            return TTSResult(
                audio_bytes=raw,
                audio_format="mp3",
                sample_rate=sample_rate,
                duration_ms=duration_ms,
            )

        return await _call_tts()


class MockTTSAdapter(BaseTTSAdapter):
    """Mock TTS adapter returning valid 320-byte-aligned PCM frames."""

    async def synthesize(
        self,
        text: str,
        *,
        voice: str | None = None,
        audio_format: str = "pcm",
        sample_rate: int = 8000,
    ) -> TTSResult:
        # ~55ms per character estimated speech duration, minimum 3200 bytes for PCM
        duration_ms = max(400, len(text) * 55)
        if audio_format in {"pcm", "slin", "raw"}:
            # Emit compact valid 320-byte-aligned silent PCM buffer (3200 bytes = 200ms @ 8kHz)
            pcm = pad_pcm_to_frame_multiple(b"\x00" * 3200, 320)
            return TTSResult(
                audio_bytes=pcm,
                audio_format="pcm",
                sample_rate=sample_rate,
                duration_ms=duration_ms,
            )
        return TTSResult(
            audio_bytes=text.encode("utf-8"),
            audio_format=audio_format,
            sample_rate=sample_rate,
            duration_ms=duration_ms,
        )


def build_tts_adapter(settings: Settings | None = None, *, provider_override: str | None = None) -> BaseTTSAdapter:
    cfg = settings or get_settings()
    selected = provider_override or cfg.tts_provider
    if selected == "openai" and cfg.openai_api_key:
        return OpenAITTSAdapter(
            api_key=cfg.openai_api_key,
            model=cfg.openai_tts_model,
            default_voice=cfg.openai_tts_voice,
            timeout_seconds=cfg.speech_timeout_seconds,
        )
    if selected == "openai" and not cfg.demo_mode:
        return OpenAITTSAdapter(
            api_key="",
            model=cfg.openai_tts_model,
            default_voice=cfg.openai_tts_voice,
            timeout_seconds=cfg.speech_timeout_seconds,
        )
    return MockTTSAdapter()
