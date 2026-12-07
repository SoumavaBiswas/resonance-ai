"""Speech-to-Text (STT) abstractions and OpenAI Whisper + Mock adapters."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
import io
import struct

import openai
from openai import AsyncOpenAI
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.core.config import Settings, get_settings
from app.core.exceptions import ExternalIntegrationError


class STTError(ExternalIntegrationError):
    """Speech-to-text processing failure."""

    def __init__(self, message: str, *, retryable: bool = False) -> None:
        super().__init__(
            message,
            error_code="STT_ERROR",
            details={"retryable": retryable},
        )
        self.retryable = retryable


class RetryableSTTError(STTError):
    def __init__(self, message: str) -> None:
        super().__init__(message, retryable=True)


@dataclass(frozen=True)
class STTResult:
    text: str
    language: str | None = None
    confidence: float = 0.95
    duration_ms: int | None = None


def wrap_pcm16_as_wav(pcm_bytes: bytes, sample_rate: int = 8000, channels: int = 1) -> bytes:
    """Wrap raw 16-bit little-endian PCM bytes in a minimal RIFF/WAV container."""
    byte_rate = sample_rate * channels * 2
    block_align = channels * 2
    data_size = len(pcm_bytes)
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        36 + data_size,
        b"WAVE",
        b"fmt ",
        16,
        1,  # PCM format
        channels,
        sample_rate,
        byte_rate,
        block_align,
        16,  # bits per sample
        b"data",
        data_size,
    )
    return header + pcm_bytes


class BaseSTTAdapter(ABC):
    """Provider-independent Speech-to-Text interface."""

    @abstractmethod
    async def transcribe(
        self,
        audio_bytes: bytes,
        *,
        audio_format: str = "wav",
        language_hint: str | None = None,
        sample_rate: int = 8000,
    ) -> STTResult:
        """Transcribe spoken audio bytes to text."""


class WhisperSTTAdapter(BaseSTTAdapter):
    """OpenAI Whisper STT adapter with WAV wrapping for raw PCM and retries."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "whisper-1",
        timeout_seconds: int = 30,
    ) -> None:
        if not api_key:
            raise STTError("OPENAI_API_KEY is required for WhisperSTTAdapter")
        self.model = model
        self._client = AsyncOpenAI(
            api_key=api_key,
            timeout=float(timeout_seconds),
            max_retries=0,
        )

    async def transcribe(
        self,
        audio_bytes: bytes,
        *,
        audio_format: str = "wav",
        language_hint: str | None = None,
        sample_rate: int = 8000,
    ) -> STTResult:
        if not audio_bytes:
            return STTResult(text="", language=language_hint, confidence=0.0, duration_ms=0)

        payload_bytes = audio_bytes
        filename = f"audio.{audio_format}"
        if audio_format in {"pcm", "slin", "raw"}:
            payload_bytes = wrap_pcm16_as_wav(audio_bytes, sample_rate=sample_rate)
            filename = "audio.wav"

        @retry(
            retry=retry_if_exception_type(RetryableSTTError),
            stop=stop_after_attempt(3),
            wait=wait_exponential(multiplier=0.5, min=0.5, max=3.0),
            reraise=True,
        )
        async def _call_whisper() -> STTResult:
            audio_file = io.BytesIO(payload_bytes)
            audio_file.name = filename
            kwargs: dict = {
                "model": self.model,
                "file": audio_file,
                "response_format": "verbose_json",
            }
            if language_hint and len(language_hint) == 2:
                kwargs["language"] = language_hint

            try:
                resp = await self._client.audio.transcriptions.create(**kwargs)
            except (openai.APITimeoutError, openai.APIConnectionError, openai.RateLimitError) as exc:
                raise RetryableSTTError(f"Transient Whisper error: {exc}") from exc
            except openai.APIStatusError as exc:
                if exc.status_code >= 500:
                    raise RetryableSTTError(f"Whisper server error ({exc.status_code})") from exc
                raise STTError(f"Whisper API error ({exc.status_code}): {exc.message}") from exc
            except openai.OpenAIError as exc:
                raise STTError(f"Whisper transcription error: {exc}") from exc

            duration_sec = getattr(resp, "duration", None)
            duration_ms = int(duration_sec * 1000) if duration_sec else None
            detected_lang = getattr(resp, "language", None) or language_hint
            text = (getattr(resp, "text", "") or "").strip()
            return STTResult(
                text=text,
                language=detected_lang,
                confidence=0.94 if text else 0.0,
                duration_ms=duration_ms,
            )

        return await _call_whisper()


class MockSTTAdapter(BaseSTTAdapter):
    """Mock STT adapter for demo mode and automated tests."""

    async def transcribe(
        self,
        audio_bytes: bytes,
        *,
        audio_format: str = "wav",
        language_hint: str | None = None,
        sample_rate: int = 8000,
    ) -> STTResult:
        if not audio_bytes:
            return STTResult(text="", language=language_hint or "en", confidence=0.0, duration_ms=0)
        # In mock mode, UTF-8 encoded text bytes can be sent directly as synthetic audio
        try:
            decoded = audio_bytes.decode("utf-8").strip()
            if decoded and all(ch.isprintable() or ch.isspace() for ch in decoded):
                return STTResult(
                    text=decoded,
                    language=language_hint or "en",
                    confidence=0.98,
                    duration_ms=max(400, len(decoded) * 55),
                )
        except UnicodeDecodeError:
            pass

        # Binary PCM fallback: estimate duration from byte length
        duration_ms = max(200, int((len(audio_bytes) / max(1, sample_rate * 2)) * 1000))
        return STTResult(
            text="The stay was pleasant and the staff were helpful.",
            language=language_hint or "en",
            confidence=0.9,
            duration_ms=duration_ms,
        )


def build_stt_adapter(settings: Settings | None = None, *, provider_override: str | None = None) -> BaseSTTAdapter:
    cfg = settings or get_settings()
    selected = provider_override or cfg.stt_provider
    if selected == "whisper" and cfg.openai_api_key:
        return WhisperSTTAdapter(
            api_key=cfg.openai_api_key,
            model=cfg.whisper_model,
            timeout_seconds=cfg.speech_timeout_seconds,
        )
    if selected == "whisper" and not cfg.demo_mode:
        return WhisperSTTAdapter(
            api_key="",
            model=cfg.whisper_model,
            timeout_seconds=cfg.speech_timeout_seconds,
        )
    return MockSTTAdapter()
