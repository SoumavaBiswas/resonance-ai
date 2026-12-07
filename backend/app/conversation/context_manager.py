"""Conversation context manager tracking session memory and covered topics."""

from dataclasses import dataclass, field

from app.conversation.state_machine import detect_topics
from app.integrations.llm.base import LLMMessage
from app.models.enums import ConversationState


@dataclass
class TurnRecord:
    speaker: str  # "ai" | "guest" | "system"
    content: str
    state_at_turn: str
    detected_language: str | None = None
    stt_confidence: float | None = None
    audio_duration_ms: int | None = None


@dataclass
class ConversationContext:
    """In-memory session context synchronized with ConversationSession DB rows."""

    guest_name: str
    hotel_name: str = "our hotel"
    preferred_language: str = "en"
    stay_context: str | None = None
    state: ConversationState = ConversationState.INITIATED
    detected_language: str | None = None
    turn_count: int = 0
    follow_up_turns: int = 0
    ambiguity_count: int = 0
    silence_count: int = 0
    covered_topics: list[str] = field(default_factory=list)
    history: list[TurnRecord] = field(default_factory=list)

    def add_turn(
        self,
        speaker: str,
        content: str,
        state: ConversationState,
        *,
        detected_language: str | None = None,
        stt_confidence: float | None = None,
        audio_duration_ms: int | None = None,
    ) -> TurnRecord:
        record = TurnRecord(
            speaker=speaker,
            content=content,
            state_at_turn=state.value,
            detected_language=detected_language,
            stt_confidence=stt_confidence,
            audio_duration_ms=audio_duration_ms,
        )
        self.history.append(record)
        self.turn_count += 1
        if speaker == "guest" and content:
            for topic in detect_topics(content):
                if topic not in self.covered_topics:
                    self.covered_topics.append(topic)
            if detected_language:
                self.detected_language = detected_language
        return record

    def to_llm_messages(self, system_prompt: str) -> list[LLMMessage]:
        messages = [LLMMessage(role="system", content=system_prompt)]
        for turn in self.history[-12:]:
            role = "assistant" if turn.speaker == "ai" else "user"
            messages.append(LLMMessage(role=role, content=turn.content))
        return messages

    def format_transcript(self) -> str:
        lines: list[str] = []
        for turn in self.history:
            label = "AI" if turn.speaker == "ai" else "Guest"
            lines.append(f"{label}: {turn.content}")
        return "\n".join(lines)
