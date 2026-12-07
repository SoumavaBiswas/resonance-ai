"""Workflow orchestration: call execution, conversation turns, feedback extraction, WhatsApp delivery."""

from datetime import UTC, timedelta
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.conversation.context_manager import ConversationContext, TurnRecord
from app.conversation.engine import ConversationEngine
from app.core.config import Settings, get_settings
from app.core.database import utc_now
from app.core.exceptions import ExternalIntegrationError, NotFoundError
from app.core.logging import get_logger
from app.feedback.analyzer import FeedbackAnalyzer
from app.feedback.eligibility import ReviewEligibilityEvaluator
from app.integrations.llm.base import LLMResult
from app.integrations.llm.factory import LLMProviderFactory
from app.integrations.speech.stt import build_stt_adapter
from app.integrations.speech.tts import build_tts_adapter
from app.integrations.telephony import (
    DEMO_SCENARIO_SCRIPTS,
    OutboundCallRequest,
    build_telephony_adapter,
)
from app.integrations.whatsapp import (
    WhatsAppSendRequest,
    build_whatsapp_adapter,
    format_review_message,
)
from app.models.entities import (
    Call,
    ConversationMessage,
    ConversationSession,
    FeedbackRecord,
    Guest,
    LLMUsageLog,
    OutboxEvent,
    WhatsAppMessage,
)
from app.models.enums import (
    CallStatus,
    ConversationState,
    OutboxStatus,
    WhatsAppStatus,
)
from app.services.config_service import (
    get_integrations_config_dict,
    get_llm_config_dict,
)

logger = get_logger(__name__)


class WorkflowService:
    """Executes asynchronous call, conversation, analysis, and WhatsApp workflows."""

    def __init__(self, db: AsyncSession, settings: Settings | None = None) -> None:
        self.db = db
        self.settings = settings or get_settings()

    async def _load_call(self, call_id: uuid.UUID) -> Call:
        stmt = (
            select(Call)
            .options(
                selectinload(Call.session).selectinload(ConversationSession.messages),
                selectinload(Call.feedback),
                selectinload(Call.whatsapp_messages),
            )
            .execution_options(populate_existing=True)
            .where(Call.id == call_id)
        )
        call = (await self.db.execute(stmt)).scalar_one_or_none()
        if call is None:
            raise NotFoundError(f"Call {call_id} not found")
        return call

    async def _build_engine(self) -> tuple[ConversationEngine, str, str]:
        llm_cfg = await get_llm_config_dict(self.db, self.settings)
        int_cfg = await get_integrations_config_dict(self.db, self.settings)
        llm = LLMProviderFactory.build(self.settings, override=llm_cfg)
        stt = build_stt_adapter(
            self.settings, provider_override=int_cfg.get("stt_provider")
        )
        tts = build_tts_adapter(
            self.settings, provider_override=int_cfg.get("tts_provider")
        )
        engine = ConversationEngine(llm_provider=llm, stt_adapter=stt, tts_adapter=tts)
        return engine, llm.provider_name, llm.config.model

    def _hydrate_context(self, call: Call, session_row: ConversationSession) -> ConversationContext:
        history = [
            TurnRecord(
                speaker=m.speaker,
                content=m.content,
                state_at_turn=m.state_at_turn,
                detected_language=m.detected_language,
                stt_confidence=m.stt_confidence,
                audio_duration_ms=m.audio_duration_ms,
            )
            for m in sorted(session_row.messages, key=lambda x: x.sequence_number)
        ]
        follow_up_turns = sum(
            1
            for m in history
            if m.speaker == "ai" and m.state_at_turn == ConversationState.FOLLOW_UP.value
        )
        return ConversationContext(
            guest_name=call.guest_name,
            hotel_name=call.hotel_name or "our hotel",
            preferred_language=call.preferred_language,
            stay_context=call.stay_context,
            state=ConversationState(session_row.state),
            detected_language=session_row.detected_language,
            turn_count=session_row.turn_count,
            follow_up_turns=follow_up_turns,
            ambiguity_count=session_row.ambiguity_count,
            silence_count=session_row.silence_count,
            covered_topics=list(session_row.covered_topics or []),
            history=history,
        )

    def _log_llm_usage(
        self,
        call_id: uuid.UUID,
        operation: str,
        llm_res: LLMResult | None,
        *,
        success: bool = True,
        error_message: str | None = None,
    ) -> None:
        if llm_res is None and success:
            return
        self.db.add(
            LLMUsageLog(
                call_id=call_id,
                provider=llm_res.provider if llm_res else "unknown",
                model=llm_res.model if llm_res else "unknown",
                operation=operation,
                prompt_tokens=llm_res.prompt_tokens if llm_res else 0,
                completion_tokens=llm_res.completion_tokens if llm_res else 0,
                total_tokens=llm_res.total_tokens if llm_res else 0,
                latency_ms=llm_res.latency_ms if llm_res else 0.0,
                success=success,
                error_message=error_message,
            )
        )

    async def execute_outbound_call(self, call_id: uuid.UUID) -> Call:
        """Initiate an outbound call via Mock or Exotel adapter."""
        call = await self._load_call(call_id)
        if call.status == CallStatus.CANCELLED.value:
            return call

        int_cfg = await get_integrations_config_dict(self.db, self.settings)
        telephony = build_telephony_adapter(
            self.settings,
            provider_override=int_cfg.get("telephony_provider"),
            force_mock=call.is_simulated,
        )

        call.status = CallStatus.INITIATING.value
        call.started_at = call.started_at or utc_now()
        await self.db.flush()

        try:
            outbound_res = await telephony.initiate_call(
                OutboundCallRequest(
                    call_id=str(call.id),
                    to_phone=call.phone_number,
                    guest_name=call.guest_name,
                    hotel_name=call.hotel_name,
                    preferred_language=call.preferred_language,
                    scenario=call.simulation_scenario,
                )
            )
        except ExternalIntegrationError as exc:
            call.status = CallStatus.FAILED.value
            call.ended_at = utc_now()
            call.failure_reason = str(exc)
            if call.session:
                call.session.state = ConversationState.FAILED.value
                call.session.ended_at = utc_now()
            await self.db.commit()
            return await self._load_call(call.id)

        call.exotel_call_sid = outbound_res.external_call_id
        call.status = outbound_res.status.value

        if not call.is_simulated:
            # Live Exotel calls progress asynchronously via WebSocket AgentStream & StatusCallback webhooks
            await self.db.commit()
            return await self._load_call(call.id)

        # Simulated Call Execution
        scenario = call.simulation_scenario or "positive"
        if scenario in {"failed", "no_answer"}:
            call.status = outbound_res.status.value
            call.ended_at = utc_now()
            call.duration_seconds = 0
            call.failure_reason = outbound_res.raw_response.get("reason", f"Simulated {scenario}")
            if call.session:
                call.session.state = ConversationState.FAILED.value
                call.session.ended_at = utc_now()
            await self.db.commit()
            return await self._load_call(call.id)

        # Answer call and start AI session
        session_row = call.session
        if session_row is None:
            session_row = ConversationSession(call_id=call.id)
            self.db.add(session_row)
            await self.db.flush()

        engine, provider_name, model_name = await self._build_engine()
        session_row.llm_provider = provider_name
        session_row.llm_model = model_name
        ctx = self._hydrate_context(call, session_row)

        call.status = CallStatus.IN_PROGRESS.value
        if not session_row.messages:
            greeting_out = await engine.start_session(ctx)
            self._append_message(
                session_row, call.id, "ai", greeting_out.ai_text, greeting_out.next_state.value
            )
            session_row.state = greeting_out.next_state.value
            session_row.turn_count = ctx.turn_count

        if scenario == "interactive":
            # Interactive simulator waits for UI user utterances turn-by-turn
            await self.db.commit()
            return await self._load_call(call.id)

        script = DEMO_SCENARIO_SCRIPTS.get(scenario, DEMO_SCENARIO_SCRIPTS["positive"])
        for utterance in script["guest_utterances"]:
            turn_out = await engine.process_guest_utterance(ctx, utterance)
            if utterance:
                self._append_message(
                    session_row,
                    call.id,
                    "guest",
                    utterance,
                    turn_out.previous_state.value,
                    stt_confidence=0.98,
                    detected_language=call.preferred_language,
                )
            self._append_message(
                session_row, call.id, "ai", turn_out.ai_text, turn_out.next_state.value
            )
            self._log_llm_usage(call.id, "conversation_turn", turn_out.llm_result)
            session_row.state = turn_out.next_state.value
            session_row.turn_count = ctx.turn_count
            session_row.silence_count = ctx.silence_count
            session_row.ambiguity_count = ctx.ambiguity_count
            session_row.covered_topics = list(ctx.covered_topics)
            if turn_out.should_end_call:
                break

        terminal_status: CallStatus = script["terminal_status"]
        call.status = terminal_status.value
        call.ended_at = utc_now()
        call.duration_seconds = int(script.get("duration_seconds", 45))
        call.recording_url = f"mock://recordings/{call.id}.wav"
        session_row.ended_at = utc_now()
        if terminal_status != CallStatus.COMPLETED:
            call.failure_reason = f"Call ended with status {terminal_status.value}"

        await self.db.flush()

        if terminal_status == CallStatus.COMPLETED:
            await self.finalize_conversation_and_analyze(call.id, auto_dispatch_whatsapp=True)
        else:
            await self.db.commit()

        return await self._load_call(call.id)

    async def process_interactive_turn(
        self, call_id: uuid.UUID, guest_utterance: str
    ) -> tuple[Call, object]:
        """Process a single live/interactive guest utterance on an in-progress call."""
        call = await self._load_call(call_id)
        session_row = call.session
        if session_row is None:
            session_row = ConversationSession(call_id=call.id)
            self.db.add(session_row)
            await self.db.flush()

        engine, provider_name, model_name = await self._build_engine()
        session_row.llm_provider = provider_name
        session_row.llm_model = model_name
        ctx = self._hydrate_context(call, session_row)

        if not session_row.messages:
            greeting_out = await engine.start_session(ctx)
            self._append_message(
                session_row, call.id, "ai", greeting_out.ai_text, greeting_out.next_state.value
            )
            session_row.state = greeting_out.next_state.value
            session_row.turn_count = ctx.turn_count
            call.status = CallStatus.IN_PROGRESS.value
            call.started_at = call.started_at or utc_now()
            if not guest_utterance.strip():
                await self.db.commit()
                return await self._load_call(call.id), greeting_out

        turn_out = await engine.process_guest_utterance(ctx, guest_utterance)
        if guest_utterance.strip():
            self._append_message(
                session_row,
                call.id,
                "guest",
                guest_utterance.strip(),
                turn_out.previous_state.value,
                stt_confidence=0.98,
                detected_language=call.preferred_language,
            )
        self._append_message(
            session_row, call.id, "ai", turn_out.ai_text, turn_out.next_state.value
        )
        self._log_llm_usage(call.id, "conversation_turn", turn_out.llm_result)

        session_row.state = turn_out.next_state.value
        session_row.turn_count = ctx.turn_count
        session_row.silence_count = ctx.silence_count
        session_row.ambiguity_count = ctx.ambiguity_count
        session_row.covered_topics = list(ctx.covered_topics)

        if turn_out.should_end_call:
            if turn_out.outcome == "busy":
                call.status = CallStatus.BUSY.value
            elif turn_out.outcome == "no_response":
                call.status = CallStatus.NO_ANSWER.value
            else:
                call.status = CallStatus.COMPLETED.value
            call.ended_at = utc_now()
            if call.started_at:
                started_utc = (
                    call.started_at
                    if call.started_at.tzinfo is not None
                    else call.started_at.replace(tzinfo=UTC)
                )
                call.duration_seconds = max(
                    5, int((call.ended_at - started_utc).total_seconds())
                )
            session_row.ended_at = utc_now()
            await self.db.flush()
            if call.status == CallStatus.COMPLETED.value and turn_out.outcome != "wrong_person":
                await self.finalize_conversation_and_analyze(call.id, auto_dispatch_whatsapp=True)
            else:
                await self.db.commit()
        else:
            call.status = CallStatus.IN_PROGRESS.value
            await self.db.commit()

        return await self._load_call(call.id), turn_out

    async def finalize_conversation_and_analyze(
        self, call_id: uuid.UUID, *, auto_dispatch_whatsapp: bool = True
    ) -> FeedbackRecord:
        """Extract structured feedback, evaluate eligibility, and trigger WhatsApp if eligible."""
        call = await self._load_call(call_id)
        if call.feedback is not None:
            return call.feedback

        llm_cfg = await get_llm_config_dict(self.db, self.settings)
        int_cfg = await get_integrations_config_dict(self.db, self.settings)
        llm = LLMProviderFactory.build(self.settings, override=llm_cfg)
        analyzer = FeedbackAnalyzer(llm)

        transcript_lines = []
        if call.session:
            for m in sorted(call.session.messages, key=lambda x: x.sequence_number):
                speaker = "AI" if m.speaker == "ai" else "Guest"
                transcript_lines.append(f"{speaker}: {m.content}")
        transcript_text = "\n".join(transcript_lines)

        analysis = await analyzer.analyze(transcript_text, hotel_name=call.hotel_name)
        self._log_llm_usage(
            call.id,
            "feedback_extraction",
            analysis.llm_result,
            success=not analysis.used_fallback,
            error_message=analysis.error_message,
        )

        # Check WhatsApp cooldown for duplicate prevention
        cooldown_cutoff = utc_now() - timedelta(hours=self.settings.whatsapp_cooldown_hours)
        recent_wa = (
            await self.db.execute(
                select(WhatsAppMessage).where(
                    WhatsAppMessage.guest_id == call.guest_id,
                    WhatsAppMessage.status.in_(
                        [
                            WhatsAppStatus.ENQUEUED.value,
                            WhatsAppStatus.SENT.value,
                            WhatsAppStatus.DELIVERED.value,
                            WhatsAppStatus.READ.value,
                        ]
                    ),
                    WhatsAppMessage.created_at >= cooldown_cutoff,
                )
            )
        ).scalar_one_or_none()

        guest = await self.db.get(Guest, call.guest_id)
        min_score = int(
            int_cfg.get(
                "review_eligibility_min_score", self.settings.review_eligibility_min_score
            )
        )
        evaluator = ReviewEligibilityEvaluator(min_satisfaction_score=min_score)
        decision = evaluator.evaluate(
            feedback=analysis.extracted,
            review_url=call.review_url,
            consent_given=call.consent_given,
            whatsapp_consent=call.whatsapp_consent,
            do_not_call=guest.do_not_call if guest else False,
            already_sent_recently=recent_wa is not None,
        )

        feedback_row = FeedbackRecord(
            call_id=call.id,
            guest_id=call.guest_id,
            overall_sentiment=analysis.extracted.overall_sentiment,
            satisfaction_score=analysis.extracted.satisfaction_score,
            categories=analysis.extracted.categories.non_null_dict(),
            complaints=analysis.extracted.complaints,
            suggestions=analysis.extracted.suggestions,
            positive_comments=analysis.extracted.positive_comments,
            summary=analysis.extracted.summary,
            confidence=analysis.extracted.confidence,
            unresolved_serious_complaint=analysis.extracted.unresolved_serious_complaint,
            review_eligible=decision.eligible,
            eligibility_reason=decision.reason,
            raw_llm_output=analysis.extracted.model_dump(),
        )
        self.db.add(feedback_row)
        await self.db.flush()

        wa_message_row: WhatsAppMessage | None = None
        if decision.eligible and call.review_url:
            wa_provider = (
                "mock"
                if call.is_simulated
                else str(int_cfg.get("whatsapp_provider", self.settings.whatsapp_provider))
            )
            wa_message_row = WhatsAppMessage(
                call_id=call.id,
                guest_id=call.guest_id,
                feedback_id=feedback_row.id,
                idempotency_key=f"wa_review:{call.id}",
                provider=wa_provider,
                destination_phone=call.phone_number,
                template_id=self.settings.gupshup_template_id or None,
                message_content=format_review_message(call.review_url),
                review_url=call.review_url,
                status=WhatsAppStatus.PENDING.value,
            )
            self.db.add(wa_message_row)
            await self.db.flush()

            self.db.add(
                OutboxEvent(
                    aggregate_type="whatsapp_message",
                    aggregate_id=wa_message_row.id,
                    event_type="whatsapp.send",
                    idempotency_key=f"wa_send:{wa_message_row.id}",
                    payload={"whatsapp_message_id": str(wa_message_row.id)},
                    status=OutboxStatus.PENDING.value,
                    next_attempt_at=utc_now(),
                )
            )

        await self.db.commit()

        if wa_message_row is not None and auto_dispatch_whatsapp:
            await self.deliver_whatsapp_message(wa_message_row.id)

        await self.db.refresh(feedback_row)
        return feedback_row

    async def deliver_whatsapp_message(self, whatsapp_message_id: uuid.UUID) -> WhatsAppMessage:
        """Idempotently send a pending WhatsApp review message."""
        wa = await self.db.get(WhatsAppMessage, whatsapp_message_id)
        if wa is None:
            raise NotFoundError(f"WhatsAppMessage {whatsapp_message_id} not found")

        if wa.status in {
            WhatsAppStatus.SENT.value,
            WhatsAppStatus.DELIVERED.value,
            WhatsAppStatus.READ.value,
        }:
            return wa

        call = await self.db.get(Call, wa.call_id)
        int_cfg = await get_integrations_config_dict(self.db, self.settings)
        adapter = build_whatsapp_adapter(
            self.settings,
            provider_override=int_cfg.get("whatsapp_provider"),
            force_mock=bool(call.is_simulated if call else True),
        )

        try:
            res = await adapter.send_review_message(
                WhatsAppSendRequest(
                    destination_phone=wa.destination_phone,
                    guest_name=call.guest_name if call else "Guest",
                    review_url=wa.review_url,
                    message_content=wa.message_content,
                    template_id=wa.template_id,
                    idempotency_key=wa.idempotency_key,
                )
            )
            wa.gupshup_message_id = res.external_message_id
            wa.status = res.status.value
            wa.provider = res.provider
            wa.sent_at = utc_now()
            if res.status == WhatsAppStatus.DELIVERED:
                wa.delivered_at = utc_now()
            wa.error_reason = None
        except ExternalIntegrationError as exc:
            wa.retry_count += 1
            wa.status = WhatsAppStatus.FAILED.value
            wa.error_reason = str(exc)

        await self.db.commit()
        await self.db.refresh(wa)
        return wa

    @staticmethod
    def _append_message(
        session_row: ConversationSession,
        call_id: uuid.UUID,
        speaker: str,
        content: str,
        state_at_turn: str,
        *,
        stt_confidence: float | None = None,
        detected_language: str | None = None,
        audio_duration_ms: int | None = None,
    ) -> ConversationMessage:
        next_seq = len(session_row.messages) + 1
        msg = ConversationMessage(
            session_id=session_row.id,
            call_id=call_id,
            speaker=speaker,
            sequence_number=next_seq,
            content=content,
            state_at_turn=state_at_turn,
            stt_confidence=stt_confidence,
            detected_language=detected_language,
            audio_duration_ms=audio_duration_ms,
        )
        session_row.messages.append(msg)
        return msg
