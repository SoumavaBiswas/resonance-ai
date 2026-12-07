"""Pydantic v2 schemas for structured feedback extraction and eligibility."""

from typing import Literal

from pydantic import BaseModel, Field

CategorySentiment = Literal["positive", "neutral", "negative"]
OverallSentiment = Literal["positive", "neutral", "negative", "mixed"]


class FeedbackCategories(BaseModel):
    cleanliness: CategorySentiment | None = None
    staff: CategorySentiment | None = None
    food: CategorySentiment | None = None
    room: CategorySentiment | None = None
    checkin: CategorySentiment | None = None
    facilities: CategorySentiment | None = None

    def non_null_dict(self) -> dict[str, str]:
        return {k: v for k, v in self.model_dump().items() if v is not None}


class ExtractedFeedback(BaseModel):
    overall_sentiment: OverallSentiment
    satisfaction_score: int = Field(ge=1, le=5)
    categories: FeedbackCategories = Field(default_factory=FeedbackCategories)
    complaints: list[str] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
    positive_comments: list[str] = Field(default_factory=list)
    summary: str = Field(min_length=3)
    confidence: float = Field(default=0.85, ge=0.0, le=1.0)
    unresolved_serious_complaint: bool = False


class EligibilityDecision(BaseModel):
    eligible: bool
    reason: str
