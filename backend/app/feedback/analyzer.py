"""LLM-powered structured feedback extraction with deterministic fallback."""

from dataclasses import dataclass

from app.conversation.prompts import build_feedback_extraction_system_prompt
from app.feedback.schemas import ExtractedFeedback
from app.integrations.llm.base import BaseLLMProvider, LLMMessage, LLMProviderError, LLMResult
from app.integrations.llm.mock import MockLLMProvider


@dataclass
class FeedbackAnalysisResult:
    extracted: ExtractedFeedback
    llm_result: LLMResult | None
    used_fallback: bool = False
    error_message: str | None = None


class FeedbackAnalyzer:
    """Extracts validated structured feedback from a completed call transcript."""

    def __init__(self, llm_provider: BaseLLMProvider) -> None:
        self.llm_provider = llm_provider

    async def analyze(
        self,
        transcript: str,
        *,
        hotel_name: str | None = None,
    ) -> FeedbackAnalysisResult:
        cleaned = (transcript or "").strip()
        if not cleaned or "guest:" not in cleaned.lower():
            return FeedbackAnalysisResult(
                extracted=ExtractedFeedback(
                    overall_sentiment="neutral",
                    satisfaction_score=3,
                    summary="No substantive guest feedback was captured during the call.",
                    confidence=0.4,
                    unresolved_serious_complaint=False,
                ),
                llm_result=None,
                used_fallback=False,
            )

        messages = [
            LLMMessage(role="system", content=build_feedback_extraction_system_prompt()),
            LLMMessage(
                role="user",
                content=(
                    f"Hotel: {hotel_name or 'Hotel'}\n"
                    "Transcript:\n"
                    f"{cleaned}"
                ),
            ),
        ]

        try:
            extracted, llm_res = await self.llm_provider.generate_structured(
                messages, ExtractedFeedback
            )
            return FeedbackAnalysisResult(
                extracted=extracted,
                llm_result=llm_res,
                used_fallback=False,
            )
        except LLMProviderError as exc:
            # Deterministic fallback so call completion never loses feedback
            fallback_provider = MockLLMProvider()
            extracted, fallback_res = await fallback_provider.generate_structured(
                messages, ExtractedFeedback
            )
            return FeedbackAnalysisResult(
                extracted=extracted,
                llm_result=fallback_res,
                used_fallback=True,
                error_message=str(exc),
            )
