"""Provider- and telephony-independent AI Conversation Engine."""

from dataclasses import dataclass

from app.conversation.context_manager import ConversationContext
from app.conversation.prompts import (
    build_conversational_system_prompt,
    busy_closing_line,
    consent_check_line,
    final_closing_line,
    greeting_line,
    no_response_closing_line,
    overall_feedback_line,
    silence_reprompt_line,
    wrong_person_closing_line,
)
from app.conversation.state_machine import ConversationStateMachine, GuestIntent
from app.integrations.llm.base import BaseLLMProvider, LLMProviderError, LLMResult
from app.integrations.speech.stt import BaseSTTAdapter, STTError
from app.integrations.speech.tts import BaseTTSAdapter, TTSError, TTSResult
from app.models.enums import ConversationState


@dataclass
class ConversationTurnOutput:
    ai_text: str
    previous_state: ConversationState
    next_state: ConversationState
    intent: GuestIntent
    should_end_call: bool
    outcome: str
    llm_result: LLMResult | None = None
    tts_result: TTSResult | None = None
    stt_text: str | None = None
    stt_confidence: float | None = None
    detected_language: str | None = None


class ConversationEngine:
    """Orchestrates STT -> Context -> State Machine -> LLM -> Guardrails -> TTS."""

    def __init__(
        self,
        *,
        llm_provider: BaseLLMProvider,
        stt_adapter: BaseSTTAdapter | None = None,
        tts_adapter: BaseTTSAdapter | None = None,
        state_machine: ConversationStateMachine | None = None,
    ) -> None:
        self.llm_provider = llm_provider
        self.stt_adapter = stt_adapter
        self.tts_adapter = tts_adapter
        self.state_machine = state_machine or ConversationStateMachine()

    async def start_session(self, ctx: ConversationContext) -> ConversationTurnOutput:
        """Produce the initial greeting turn when a call is answered."""
        prev_state = ctx.state
        ctx.state = ConversationState.GREETING
        text = greeting_line(ctx.guest_name)
        ctx.add_turn("ai", text, ctx.state)
        tts_res = await self._synthesize_safe(text)
        return ConversationTurnOutput(
            ai_text=text,
            previous_state=prev_state,
            next_state=ctx.state,
            intent=GuestIntent.CONFIRM_IDENTITY,
            should_end_call=False,
            outcome="in_progress",
            tts_result=tts_res,
        )

    async def process_guest_utterance(
        self,
        ctx: ConversationContext,
        guest_text: str,
        *,
        detected_language: str | None = None,
        stt_confidence: float | None = None,
        audio_duration_ms: int | None = None,
    ) -> ConversationTurnOutput:
        """Process transcribed guest text through state machine and LLM."""
        prev_state = ctx.state
        cleaned = (guest_text or "").strip()

        if cleaned:
            ctx.add_turn(
                "guest",
                cleaned,
                prev_state,
                detected_language=detected_language,
                stt_confidence=stt_confidence,
                audio_duration_ms=audio_duration_ms,
            )

        decision = self.state_machine.next_transition(
            current_state=prev_state,
            utterance=cleaned,
            follow_up_turns=ctx.follow_up_turns,
            silence_count=ctx.silence_count,
            ambiguity_count=ctx.ambiguity_count,
        )

        if decision.intent == GuestIntent.SILENCE:
            ctx.silence_count += 1
        else:
            ctx.silence_count = 0

        if decision.intent == GuestIntent.AMBIGUOUS:
            ctx.ambiguity_count += 1
        elif decision.intent == GuestIntent.FEEDBACK_CONTENT:
            ctx.ambiguity_count = 0

        if decision.next_state == ConversationState.FOLLOW_UP and not decision.should_end_call:
            ctx.follow_up_turns += 1

        ctx.state = decision.next_state
        llm_res: LLMResult | None = None

        ai_text, llm_res = await self._generate_reply_for_transition(
            ctx=ctx,
            prev_state=prev_state,
            next_state=decision.next_state,
            intent=decision.intent,
            outcome=decision.outcome,
        )
        ctx.add_turn("ai", ai_text, ctx.state)
        tts_res = await self._synthesize_safe(ai_text)

        return ConversationTurnOutput(
            ai_text=ai_text,
            previous_state=prev_state,
            next_state=decision.next_state,
            intent=decision.intent,
            should_end_call=decision.should_end_call,
            outcome=decision.outcome,
            llm_result=llm_res,
            tts_result=tts_res,
            stt_text=cleaned,
            stt_confidence=stt_confidence,
            detected_language=detected_language or ctx.detected_language,
        )

    async def process_guest_audio(
        self,
        ctx: ConversationContext,
        audio_bytes: bytes,
        *,
        audio_format: str = "pcm",
        sample_rate: int = 8000,
    ) -> ConversationTurnOutput:
        """Full audio pipeline: STT -> process_guest_utterance -> TTS."""
        if not self.stt_adapter:
            raise STTError("STT adapter is not configured on ConversationEngine")
        try:
            stt_res = await self.stt_adapter.transcribe(
                audio_bytes,
                audio_format=audio_format,
                language_hint=ctx.preferred_language,
                sample_rate=sample_rate,
            )
        except STTError:
            # Graceful speech failure recovery: treat as unclear audio rather than crashing call
            return await self.process_guest_utterance(
                ctx,
                "",
                stt_confidence=0.0,
            )

        return await self.process_guest_utterance(
            ctx,
            stt_res.text,
            detected_language=stt_res.language,
            stt_confidence=stt_res.confidence,
            audio_duration_ms=stt_res.duration_ms,
        )

    async def _generate_reply_for_transition(
        self,
        *,
        ctx: ConversationContext,
        prev_state: ConversationState,
        next_state: ConversationState,
        intent: GuestIntent,
        outcome: str,
    ) -> tuple[str, LLMResult | None]:
        if outcome == "busy":
            return busy_closing_line(), None
        if outcome == "wrong_person":
            return wrong_person_closing_line(), None
        if outcome == "no_response":
            return no_response_closing_line(), None
        if next_state == ConversationState.COMPLETED:
            return final_closing_line(ctx.guest_name), None
        if intent == GuestIntent.SILENCE:
            return silence_reprompt_line(prev_state), None

        if next_state == ConversationState.GREETING:
            return greeting_line(ctx.guest_name), None
        if next_state == ConversationState.CONSENT_CHECK:
            if intent == GuestIntent.AMBIGUOUS and prev_state == ConversationState.CONSENT_CHECK:
                return (
                    f"Just to check, {ctx.guest_name} — do you have about a minute right now to share quick feedback?",
                    None,
                )
            return consent_check_line(ctx.guest_name, ctx.hotel_name), None
        if next_state == ConversationState.OVERALL_FEEDBACK:
            if intent == GuestIntent.AMBIGUOUS and prev_state == ConversationState.OVERALL_FEEDBACK:
                return (
                    "Could you share a little bit about what stood out—such as the room, cleanliness, or staff?",
                    None,
                )
            return overall_feedback_line(), None

        # FOLLOW_UP state uses the configured LLM provider with guardrails
        system_prompt = build_conversational_system_prompt(ctx, next_state)
        llm_messages = ctx.to_llm_messages(system_prompt)
        try:
            result = await self.llm_provider.generate(llm_messages)
            reply = self._sanitize_reply(result.content)
            return reply, result
        except LLMProviderError:
            # Graceful fallback if LLM provider fails or times out mid-call
            return (
                "Thank you for sharing that. Is there anything else about your stay you'd like us to know?",
                None,
            )

    @staticmethod
    def _sanitize_reply(text: str) -> str:
        cleaned = (text or "").strip().strip('"')
        # Guardrail against forbidden compensation promises
        forbidden = ("refund", "compensat", "free night", "discount", "voucher")
        if any(term in cleaned.lower() for term in forbidden):
            return (
                "Thank you for letting us know. We will make sure the hotel team reviews your feedback. "
                "Is there anything else you'd like to share?"
            )
        return cleaned or "Thank you for sharing that. Is there anything else you'd like to add?"

    async def _synthesize_safe(self, text: str) -> TTSResult | None:
        if not self.tts_adapter:
            return None
        try:
            return await self.tts_adapter.synthesize(text)
        except TTSError:
            return None
