"""Deterministic business rules governing WhatsApp review-link eligibility."""

from urllib.parse import urlparse

from app.feedback.schemas import EligibilityDecision, ExtractedFeedback


class ReviewEligibilityEvaluator:
    """Evaluates whether a guest should receive an automated WhatsApp review link."""

    def __init__(self, *, min_satisfaction_score: int = 4) -> None:
        self.min_satisfaction_score = min_satisfaction_score

    @staticmethod
    def is_valid_review_url(url: str | None) -> bool:
        if not url or not url.strip():
            return False
        parsed = urlparse(url.strip())
        return parsed.scheme in {"http", "https"} and bool(parsed.netloc)

    def evaluate(
        self,
        *,
        feedback: ExtractedFeedback,
        review_url: str | None,
        consent_given: bool,
        whatsapp_consent: bool,
        do_not_call: bool = False,
        already_sent_recently: bool = False,
    ) -> EligibilityDecision:
        if do_not_call:
            return EligibilityDecision(eligible=False, reason="Guest is on the Do-Not-Call list")

        if not consent_given or not whatsapp_consent:
            return EligibilityDecision(
                eligible=False,
                reason="Guest has not provided WhatsApp/communication consent",
            )

        if not self.is_valid_review_url(review_url):
            return EligibilityDecision(
                eligible=False,
                reason="No valid review URL configured for this call",
            )

        if already_sent_recently:
            return EligibilityDecision(
                eligible=False,
                reason="WhatsApp review link already sent recently within cooldown window",
            )

        if feedback.overall_sentiment != "positive":
            return EligibilityDecision(
                eligible=False,
                reason=f"Overall sentiment is '{feedback.overall_sentiment}', must be 'positive'",
            )

        if feedback.satisfaction_score < self.min_satisfaction_score:
            return EligibilityDecision(
                eligible=False,
                reason=(
                    f"Satisfaction score {feedback.satisfaction_score} is below minimum "
                    f"threshold ({self.min_satisfaction_score})"
                ),
            )

        if feedback.unresolved_serious_complaint or feedback.complaints:
            return EligibilityDecision(
                eligible=False,
                reason="Guest reported unresolved complaints; review link suppressed",
            )

        return EligibilityDecision(
            eligible=True,
            reason=(
                f"Positive sentiment with score {feedback.satisfaction_score}/5 and no unresolved complaints"
            ),
        )
