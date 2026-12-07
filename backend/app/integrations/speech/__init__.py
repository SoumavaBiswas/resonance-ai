"""Speech processing (STT & TTS) exports."""

from app.integrations.speech.stt import (
    BaseSTTAdapter,
    MockSTTAdapter,
    STTError,
    STTResult,
    WhisperSTTAdapter,
    build_stt_adapter,
    wrap_pcm16_as_wav,
)
from app.integrations.speech.tts import (
    BaseTTSAdapter,
    MockTTSAdapter,
    OpenAITTSAdapter,
    TTSError,
    TTSResult,
    build_tts_adapter,
    pad_pcm_to_frame_multiple,
)

__all__ = [
    "BaseSTTAdapter",
    "BaseTTSAdapter",
    "MockSTTAdapter",
    "MockTTSAdapter",
    "OpenAITTSAdapter",
    "STTError",
    "STTResult",
    "TTSError",
    "TTSResult",
    "WhisperSTTAdapter",
    "build_stt_adapter",
    "build_tts_adapter",
    "pad_pcm_to_frame_multiple",
    "wrap_pcm16_as_wav",
]
