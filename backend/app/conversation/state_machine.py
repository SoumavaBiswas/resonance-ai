"""Explicit finite state machine controlling the AI feedback call lifecycle."""

from dataclasses import dataclass
from enum import StrEnum
import re

from app.models.enums import ConversationState


class GuestIntent(StrEnum):
    CONFIRM_IDENTITY = "confirm_identity"
    WRONG_PERSON = "wrong_person"
    CONSENT_YES = "consent_yes"
    CONSENT_NO_BUSY = "consent_no_busy"
    END_CALL = "end_call"
    NO_MORE_FEEDBACK = "no_more_feedback"
    SILENCE = "silence"
    AMBIGUOUS = "ambiguous"
    FEEDBACK_CONTENT = "feedback_content"


@dataclass(frozen=True)
class TransitionDecision:
    next_state: ConversationState
    intent: GuestIntent
    should_end_call: bool = False
    outcome: str = "in_progress"  # in_progress | completed | busy | declined | no_response | wrong_person


AFFIRMATIVE_RE = re.compile(
    r"\b(yes|yeah|yep|yup|sure|speaking|this is|go ahead|of course|okay|ok|fine|alright|definitely)\b",
    re.IGNORECASE,
)
NEGATIVE_BUSY_RE = re.compile(
    r"\b(busy|not a good time|not convenient|call later|no time|driving|meeting|can't talk|cannot talk|not now|stop calling|don't call|do not call)\b",
    re.IGNORECASE,
)
WRONG_PERSON_RE = re.compile(
    r"\b(wrong number|not me|you have the wrong|no one by that name)\b",
    re.IGNORECASE,
)
END_CALL_RE = re.compile(
    r"\b(bye|goodbye|hang up|end the call|stop|disconnect|gotta go|have to go)\b",
    re.IGNORECASE,
)
NO_MORE_RE = re.compile(
    r"(^\s*(no|nope|nothing|no thanks|thank you|thanks)\s*[.!]?\s*$|"
    r"\b(nothing else|that's all|thats all|that's everything|thats everything|all good|we're good|no more)\b)",
    re.IGNORECASE,
)
AMBIGUOUS_RE = re.compile(
    r"^\s*(hmm+|uh+|um+|okay|ok|alright|so-so|meh|maybe|i guess|normal|nothing much)\s*[.!]?\s*$",
    re.IGNORECASE,
)

TOPIC_KEYWORDS: dict[str, tuple[str, ...]] = {
    "room": ("room", "bed", "ac", "air conditioning", "bathroom", "pillow", "mattress", "tv", "balcony"),
    "cleanliness": ("clean", "dirty", "housekeeping", "dust", "stain", "hygiene", "spotless", "tidy"),
    "staff": ("staff", "service", "reception", "front desk", "manager", "helpful", "polite", "rude", "friendly"),
    "food": ("food", "breakfast", "dinner", "lunch", "restaurant", "coffee", "tea", "buffet", "meal", "menu"),
    "checkin": ("check-in", "checkin", "check out", "checkout", "arrival", "lobby", "waiting"),
    "facilities": ("wifi", "wi-fi", "pool", "gym", "parking", "elevator", "lift", "spa"),
}


def detect_topics(text: str) -> list[str]:
    lower = text.lower()
    found: list[str] = []
    for topic, keywords in TOPIC_KEYWORDS.items():
        if any(re.search(rf"\b{re.escape(kw)}\b", lower) for kw in keywords):
            found.append(topic)
    return found


class ConversationStateMachine:
    """Deterministic state transition rules keeping call lifecycle out of LLM control."""

    MAX_FEEDBACK_FOLLOW_UPS = 2
    MAX_SILENCE_COUNT = 2
    MAX_AMBIGUITY_COUNT = 2

    def classify_intent(self, state: ConversationState, text: str) -> GuestIntent:
        cleaned = (text or "").strip()
        if not cleaned:
            return GuestIntent.SILENCE

        if END_CALL_RE.search(cleaned):
            return GuestIntent.END_CALL

        if state == ConversationState.GREETING:
            if WRONG_PERSON_RE.search(cleaned):
                return GuestIntent.WRONG_PERSON
            if NEGATIVE_BUSY_RE.search(cleaned) and not AFFIRMATIVE_RE.search(cleaned):
                return GuestIntent.CONSENT_NO_BUSY
            if NO_MORE_RE.match(cleaned) and cleaned.lower().startswith("no"):
                return GuestIntent.WRONG_PERSON
            if AFFIRMATIVE_RE.search(cleaned) or len(cleaned.split()) >= 2:
                return GuestIntent.CONFIRM_IDENTITY
            return GuestIntent.AMBIGUOUS

        if state == ConversationState.CONSENT_CHECK:
            if NEGATIVE_BUSY_RE.search(cleaned) or NO_MORE_RE.match(cleaned):
                return GuestIntent.CONSENT_NO_BUSY
            if detect_topics(cleaned) or len(cleaned.split()) >= 6:
                return GuestIntent.FEEDBACK_CONTENT
            if AFFIRMATIVE_RE.search(cleaned):
                return GuestIntent.CONSENT_YES
            return GuestIntent.AMBIGUOUS

        if state in {ConversationState.OVERALL_FEEDBACK, ConversationState.FOLLOW_UP}:
            if state == ConversationState.FOLLOW_UP and NO_MORE_RE.search(cleaned):
                return GuestIntent.NO_MORE_FEEDBACK
            if detect_topics(cleaned) or len(cleaned.split()) >= 4:
                return GuestIntent.FEEDBACK_CONTENT
            if AMBIGUOUS_RE.match(cleaned) or len(cleaned.split()) <= 2:
                return GuestIntent.AMBIGUOUS
            return GuestIntent.FEEDBACK_CONTENT

        return GuestIntent.NO_MORE_FEEDBACK

    def next_transition(
        self,
        *,
        current_state: ConversationState,
        utterance: str,
        follow_up_turns: int,
        silence_count: int,
        ambiguity_count: int,
    ) -> TransitionDecision:
        intent = self.classify_intent(current_state, utterance)

        if intent == GuestIntent.SILENCE:
            if silence_count + 1 >= self.MAX_SILENCE_COUNT:
                outcome = (
                    "no_response"
                    if current_state in {ConversationState.GREETING, ConversationState.CONSENT_CHECK}
                    else "completed"
                )
                return TransitionDecision(
                    next_state=ConversationState.FAILED
                    if outcome == "no_response"
                    else ConversationState.COMPLETED,
                    intent=intent,
                    should_end_call=True,
                    outcome=outcome,
                )
            return TransitionDecision(
                next_state=current_state,
                intent=intent,
                should_end_call=False,
            )

        if intent == GuestIntent.END_CALL:
            return TransitionDecision(
                next_state=ConversationState.COMPLETED,
                intent=intent,
                should_end_call=True,
                outcome="completed",
            )

        if current_state == ConversationState.INITIATED:
            return TransitionDecision(
                next_state=ConversationState.GREETING,
                intent=intent,
            )

        if current_state == ConversationState.GREETING:
            if intent == GuestIntent.WRONG_PERSON:
                return TransitionDecision(
                    next_state=ConversationState.COMPLETED,
                    intent=intent,
                    should_end_call=True,
                    outcome="wrong_person",
                )
            if intent == GuestIntent.CONSENT_NO_BUSY:
                return TransitionDecision(
                    next_state=ConversationState.COMPLETED,
                    intent=intent,
                    should_end_call=True,
                    outcome="busy",
                )
            if intent == GuestIntent.AMBIGUOUS and ambiguity_count + 1 < self.MAX_AMBIGUITY_COUNT:
                return TransitionDecision(next_state=ConversationState.GREETING, intent=intent)
            return TransitionDecision(next_state=ConversationState.CONSENT_CHECK, intent=intent)

        if current_state == ConversationState.CONSENT_CHECK:
            if intent == GuestIntent.CONSENT_NO_BUSY:
                return TransitionDecision(
                    next_state=ConversationState.COMPLETED,
                    intent=intent,
                    should_end_call=True,
                    outcome="busy",
                )
            if intent == GuestIntent.FEEDBACK_CONTENT:
                return TransitionDecision(next_state=ConversationState.FOLLOW_UP, intent=intent)
            if intent == GuestIntent.AMBIGUOUS and ambiguity_count + 1 < self.MAX_AMBIGUITY_COUNT:
                return TransitionDecision(next_state=ConversationState.CONSENT_CHECK, intent=intent)
            return TransitionDecision(next_state=ConversationState.OVERALL_FEEDBACK, intent=intent)

        if current_state == ConversationState.OVERALL_FEEDBACK:
            if intent == GuestIntent.AMBIGUOUS and ambiguity_count + 1 < self.MAX_AMBIGUITY_COUNT:
                return TransitionDecision(next_state=ConversationState.OVERALL_FEEDBACK, intent=intent)
            return TransitionDecision(next_state=ConversationState.FOLLOW_UP, intent=intent)

        if current_state == ConversationState.FOLLOW_UP:
            if intent == GuestIntent.NO_MORE_FEEDBACK:
                return TransitionDecision(
                    next_state=ConversationState.COMPLETED,
                    intent=intent,
                    should_end_call=True,
                    outcome="completed",
                )
            if intent == GuestIntent.AMBIGUOUS and ambiguity_count + 1 >= self.MAX_AMBIGUITY_COUNT:
                return TransitionDecision(
                    next_state=ConversationState.COMPLETED,
                    intent=intent,
                    should_end_call=True,
                    outcome="completed",
                )
            if follow_up_turns >= self.MAX_FEEDBACK_FOLLOW_UPS:
                return TransitionDecision(
                    next_state=ConversationState.COMPLETED,
                    intent=intent,
                    should_end_call=True,
                    outcome="completed",
                )
            return TransitionDecision(next_state=ConversationState.FOLLOW_UP, intent=intent)

        return TransitionDecision(
            next_state=ConversationState.COMPLETED,
            intent=intent,
            should_end_call=True,
            outcome="completed",
        )
