"""Unit tests for conversation state machine, LLM providers, feedback analyzer, and eligibility."""

import json

import httpx
import pytest

from app.conversation import ConversationContext, ConversationEngine, ConversationStateMachine, GuestIntent
from app.core.config import Settings
from app.core.logging import mask_phone
from app.feedback import ExtractedFeedback, FeedbackAnalyzer, FeedbackCategories, ReviewEligibilityEvaluator
from app.integrations.llm import (
    BaseLLMProvider,
    GeminiLLMProvider,
    LLMMessage,
    LLMProviderConfig,
    LLMProviderError,
    LLMProviderFactory,
    LLMResult,
    MistralLLMProvider,
    MockLLMProvider,
)
from app.models.enums import ConversationState


def test_phone_masking_in_logs():
    assert mask_phone("+919876543210") == "+91******3210"
    assert mask_phone("9876543210") == "98****3210"
    assert mask_phone("1234") == "****"


def test_state_machine_happy_path_and_topics():
    sm = ConversationStateMachine()
    d1 = sm.next_transition(
        current_state=ConversationState.GREETING,
        utterance="Yes, speaking.",
        follow_up_turns=0,
        silence_count=0,
        ambiguity_count=0,
    )
    assert d1.next_state == ConversationState.CONSENT_CHECK

    d2 = sm.next_transition(
        current_state=ConversationState.CONSENT_CHECK,
        utterance="Sure, go ahead.",
        follow_up_turns=0,
        silence_count=0,
        ambiguity_count=0,
    )
    assert d2.next_state == ConversationState.OVERALL_FEEDBACK

    d3 = sm.next_transition(
        current_state=ConversationState.OVERALL_FEEDBACK,
        utterance="The room was good, but the food wasn't great.",
        follow_up_turns=0,
        silence_count=0,
        ambiguity_count=0,
    )
    assert d3.next_state == ConversationState.FOLLOW_UP

    d4 = sm.next_transition(
        current_state=ConversationState.FOLLOW_UP,
        utterance="No, that's everything. Thank you!",
        follow_up_turns=1,
        silence_count=0,
        ambiguity_count=0,
    )
    assert d4.next_state == ConversationState.COMPLETED
    assert d4.should_end_call is True


def test_state_machine_busy_and_silence_and_early_exit():
    sm = ConversationStateMachine()
    busy = sm.next_transition(
        current_state=ConversationState.CONSENT_CHECK,
        utterance="Sorry, I am in a meeting right now.",
        follow_up_turns=0,
        silence_count=0,
        ambiguity_count=0,
    )
    assert busy.should_end_call is True
    assert busy.outcome == "busy"

    silence1 = sm.next_transition(
        current_state=ConversationState.GREETING,
        utterance="",
        follow_up_turns=0,
        silence_count=0,
        ambiguity_count=0,
    )
    assert silence1.should_end_call is False

    silence2 = sm.next_transition(
        current_state=ConversationState.GREETING,
        utterance="",
        follow_up_turns=0,
        silence_count=1,
        ambiguity_count=0,
    )
    assert silence2.should_end_call is True
    assert silence2.outcome == "no_response"
    assert silence2.next_state == ConversationState.FAILED

    early = sm.next_transition(
        current_state=ConversationState.FOLLOW_UP,
        utterance="Actually I have to go, goodbye.",
        follow_up_turns=1,
        silence_count=0,
        ambiguity_count=0,
    )
    assert early.should_end_call is True
    assert early.intent == GuestIntent.END_CALL


class RefundPromisingLLM(BaseLLMProvider):
    provider_name = "fake"

    async def _invoke_raw(self, messages, *, json_schema=None):
        return LLMResult(
            content="We will give you a full refund and a free night voucher!",
            provider="fake",
            model="fake-1",
        )


class FailingLLM(BaseLLMProvider):
    provider_name = "failing"

    async def _invoke_raw(self, messages, *, json_schema=None):
        raise LLMProviderError("failing", "Simulated provider outage")


@pytest.mark.asyncio
async def test_conversation_engine_guardrails_and_context():
    engine = ConversationEngine(
        llm_provider=RefundPromisingLLM(
            LLMProviderConfig(provider="mock", model="fake")
        )
    )
    ctx = ConversationContext(guest_name="Aarav", hotel_name="Lotus Suites")
    start = await engine.start_session(ctx)
    assert "Hello! Am I speaking with Aarav?" in start.ai_text

    await engine.process_guest_utterance(ctx, "Yes, speaking.")
    await engine.process_guest_utterance(ctx, "Sure.")
    out = await engine.process_guest_utterance(ctx, "The AC in my room was broken.")
    # Guardrail must strip compensation promises
    assert "refund" not in out.ai_text.lower()
    assert "voucher" not in out.ai_text.lower()
    assert "room" in ctx.covered_topics


@pytest.mark.asyncio
async def test_feedback_analyzer_fallback_on_llm_failure():
    analyzer = FeedbackAnalyzer(
        FailingLLM(LLMProviderConfig(provider="mock", model="failing"))
    )
    transcript = (
        "AI: How was your stay?\n"
        "Guest: The room wasn't clean and the AC wasn't working."
    )
    result = await analyzer.analyze(transcript, hotel_name="Treebo")
    assert result.used_fallback is True
    assert result.extracted.overall_sentiment == "negative"
    assert result.extracted.satisfaction_score <= 2
    assert len(result.extracted.complaints) >= 1


def test_review_eligibility_deterministic_rules():
    evaluator = ReviewEligibilityEvaluator(min_satisfaction_score=4)

    positive_clean = ExtractedFeedback(
        overall_sentiment="positive",
        satisfaction_score=5,
        categories=FeedbackCategories(cleanliness="positive", staff="positive"),
        summary="Excellent stay.",
    )
    ok = evaluator.evaluate(
        feedback=positive_clean,
        review_url="https://g.page/r/hotel/review",
        consent_given=True,
        whatsapp_consent=True,
    )
    assert ok.eligible is True

    # Positive score 4 but unresolved AC complaint (per spec Section 8 example!)
    positive_with_complaint = ExtractedFeedback(
        overall_sentiment="positive",
        satisfaction_score=4,
        categories=FeedbackCategories(cleanliness="positive", room="negative"),
        complaints=["Air conditioning was not working properly"],
        summary="Guest liked staff but AC failed.",
        unresolved_serious_complaint=False,
    )
    denied_complaint = evaluator.evaluate(
        feedback=positive_with_complaint,
        review_url="https://g.page/r/hotel/review",
        consent_given=True,
        whatsapp_consent=True,
    )
    assert denied_complaint.eligible is False

    # Mixed sentiment denied
    mixed = ExtractedFeedback(
        overall_sentiment="mixed",
        satisfaction_score=3,
        summary="Mixed stay.",
    )
    assert (
        evaluator.evaluate(
            feedback=mixed,
            review_url="https://g.page/r/hotel/review",
            consent_given=True,
            whatsapp_consent=True,
        ).eligible
        is False
    )

    # Missing URL or missing consent or cooldown denied
    assert (
        evaluator.evaluate(
            feedback=positive_clean,
            review_url="",
            consent_given=True,
            whatsapp_consent=True,
        ).eligible
        is False
    )
    assert (
        evaluator.evaluate(
            feedback=positive_clean,
            review_url="https://g.page/r/hotel/review",
            consent_given=True,
            whatsapp_consent=False,
        ).eligible
        is False
    )
    assert (
        evaluator.evaluate(
            feedback=positive_clean,
            review_url="https://g.page/r/hotel/review",
            consent_given=True,
            whatsapp_consent=True,
            already_sent_recently=True,
        ).eligible
        is False
    )


@pytest.mark.asyncio
async def test_llm_provider_switching_and_gemini_mistral_adapters():
    settings = Settings(
        llm_provider="gemini",
        gemini_api_key="test-gem-key",
        mistral_api_key="test-mis-key",
        openai_api_key="test-oai-key",
    )
    assert LLMProviderFactory.build(settings, {"provider": "mock"}).provider_name == "mock"
    assert LLMProviderFactory.build(settings, {"provider": "gemini"}).provider_name == "gemini"
    assert LLMProviderFactory.build(settings, {"provider": "mistral"}).provider_name == "mistral"
    assert LLMProviderFactory.build(settings, {"provider": "openai"}).provider_name == "openai"

    gemini_transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": json.dumps(
                                        {
                                            "overall_sentiment": "positive",
                                            "satisfaction_score": 5,
                                            "categories": {"staff": "positive"},
                                            "complaints": [],
                                            "suggestions": [],
                                            "positive_comments": ["Great staff"],
                                            "summary": "Great stay.",
                                            "confidence": 0.95,
                                            "unresolved_serious_complaint": False,
                                        }
                                    )
                                }
                            ]
                        }
                    }
                ],
                "usageMetadata": {
                    "promptTokenCount": 50,
                    "candidatesTokenCount": 30,
                    "totalTokenCount": 80,
                },
            },
        )
    )
    gemini = GeminiLLMProvider(
        LLMProviderConfig(provider="gemini", model="gemini-2.5-flash", api_key="k"),
        transport=gemini_transport,
    )
    parsed, res = await gemini.generate_structured(
        [LLMMessage(role="user", content="Transcript")],
        ExtractedFeedback,
    )
    assert parsed.satisfaction_score == 5
    assert res.total_tokens == 80

    mistral_transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200,
            json={
                "model": "mistral-small-latest",
                "choices": [{"message": {"content": "Thank you for sharing!"}}],
                "usage": {"prompt_tokens": 20, "completion_tokens": 10, "total_tokens": 30},
            },
        )
    )
    mistral = MistralLLMProvider(
        LLMProviderConfig(provider="mistral", model="mistral-small-latest", api_key="k"),
        transport=mistral_transport,
    )
    m_res = await mistral.generate([LLMMessage(role="user", content="Good stay")])
    assert m_res.content == "Thank you for sharing!"
    assert m_res.total_tokens == 30
