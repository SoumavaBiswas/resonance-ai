"""Deterministic rule-assisted Mock LLM provider for offline Demo Mode and tests."""

import json
import re
from typing import Any

from app.integrations.llm.base import (
    BaseLLMProvider,
    LLMMessage,
    LLMProviderConfig,
    LLMResult,
)


class MockLLMProvider(BaseLLMProvider):
    """Context-aware mock LLM provider requiring zero external API credentials."""

    provider_name = "mock"

    def __init__(self, config: LLMProviderConfig | None = None) -> None:
        super().__init__(
            config
            or LLMProviderConfig(
                provider="mock",
                model="mock-hospitality-v1",
                temperature=0.3,
                max_tokens=1024,
            )
        )

    async def _invoke_raw(
        self,
        messages: list[LLMMessage],
        *,
        json_schema: dict[str, Any] | None = None,
    ) -> LLMResult:
        system_prompt = "\n".join(m.content for m in messages if m.role == "system")
        last_user = next(
            (m.content for m in reversed(messages) if m.role == "user"), ""
        )

        if json_schema is not None:
            extracted = self._extract_feedback_json(last_user)
            content = json.dumps(extracted)
            return LLMResult(
                content=content,
                provider="mock",
                model=self.config.model,
                prompt_tokens=max(40, len(last_user) // 4),
                completion_tokens=max(60, len(content) // 4),
                total_tokens=max(100, (len(last_user) + len(content)) // 4),
                latency_ms=42.0,
                parsed_json=extracted,
            )

        reply = self._generate_conversational_reply(system_prompt, last_user)
        return LLMResult(
            content=reply,
            provider="mock",
            model=self.config.model,
            prompt_tokens=max(30, len(last_user) // 4),
            completion_tokens=max(20, len(reply) // 4),
            total_tokens=max(50, (len(last_user) + len(reply)) // 4),
            latency_ms=35.0,
        )

    def _generate_conversational_reply(self, system_prompt: str, user_text: str) -> str:
        lower = user_text.lower()
        state_match = re.search(r"CURRENT_STATE:\s*(\w+)", system_prompt)
        state = state_match.group(1) if state_match else "FOLLOW_UP"

        if state == "CLOSING":
            return (
                "Thank you so much for sharing your valuable feedback with us. "
                "We truly appreciate your time and hope to welcome you again soon. Have a great day!"
            )

        has_positive = any(
            w in lower
            for w in (
                "great",
                "excellent",
                "good",
                "wonderful",
                "clean",
                "helpful",
                "polite",
                "amazing",
                "loved",
                "pleasant",
                "comfortable",
            )
        )
        has_negative = any(
            w in lower
            for w in (
                "bad",
                "dirty",
                "not working",
                "wasn't",
                "poor",
                "slow",
                "cold",
                "noisy",
                "issue",
                "problem",
                "terrible",
                "disappointing",
                "broken",
                "could have been better",
                "not great",
            )
        )

        mentioned_food = any(w in lower for w in ("food", "breakfast", "dinner", "meal", "restaurant"))
        mentioned_room = any(w in lower for w in ("room", "bed", "ac", "air conditioning", "bathroom"))
        mentioned_clean = any(w in lower for w in ("clean", "dirty", "housekeeping", "hygiene"))
        mentioned_staff = any(w in lower for w in ("staff", "service", "reception", "front desk"))

        if has_positive and has_negative:
            pos_part = "you enjoyed the staff" if mentioned_staff else "parts of your stay went well"
            if mentioned_room and not mentioned_staff and not mentioned_food:
                pos_part = "you liked the room"
            if mentioned_food:
                return (
                    f"I'm glad {pos_part}. I'm sorry to hear about the food. "
                    "Was it the food quality, variety, or something else that could have been better?"
                )
            if mentioned_room or mentioned_clean:
                return (
                    f"I'm glad {pos_part}, and I'm sorry the room experience wasn't up to expectations. "
                    "Could you share a bit more detail so our team can address it?"
                )
            return (
                f"I'm glad {pos_part}, though I'm sorry everything wasn't seamless. "
                "Could you tell me a little more about what we could improve?"
            )

        if has_negative:
            if "ac" in lower or "air conditioning" in lower:
                return (
                    "I'm sorry your experience wasn't up to expectations, especially with the AC and room comfort. "
                    "Did you get a chance to report it during your stay, or is there anything else that went wrong?"
                )
            if mentioned_clean:
                return (
                    "I'm very sorry to hear that cleanliness fell short during your stay. "
                    "Could you tell me a little more about what went wrong? Your feedback will help the hotel improve."
                )
            return (
                "I'm sorry your experience wasn't up to expectations. "
                "Could you tell me a little more about what went wrong? Your feedback will help the hotel improve."
            )

        if has_positive:
            return "That's wonderful to hear! Is there anything else you'd like to share about your stay?"

        return (
            "Thank you for sharing that. Could you tell me a bit more about how the room, "
            "cleanliness, or staff experience felt during your stay?"
        )

    def _extract_feedback_json(self, transcript_prompt: str) -> dict[str, Any]:
        guest_lines: list[str] = []
        for line in transcript_prompt.splitlines():
            stripped = line.strip()
            if stripped.lower().startswith("guest:"):
                guest_lines.append(stripped.split(":", 1)[1].strip())
        combined = " ".join(guest_lines).strip()
        lower = combined.lower()

        positive_words = (
            "excellent",
            "great",
            "good",
            "wonderful",
            "amazing",
            "helpful",
            "clean",
            "friendly",
            "polite",
            "comfortable",
            "loved",
            "pleasant",
            "smooth",
        )
        negative_words = (
            "dirty",
            "wasn't clean",
            "not clean",
            "not working",
            "wasn't working",
            "broken",
            "bad",
            "terrible",
            "poor",
            "slow",
            "rude",
            "noisy",
            "cold",
            "could have been better",
            "not great",
            "issue",
            "problem",
            "uncomfortable",
            "leaking",
        )

        pos_check_text = re.sub(
            r"\b(?:wasn't|was not|weren't|were not|not|never|hardly)\s+(?:clean|working|great|good|helpful|friendly|pleasant|comfortable)\b",
            "",
            lower,
        )
        pos_hits = sum(1 for w in positive_words if w in pos_check_text)
        neg_hits = sum(1 for w in negative_words if w in lower)

        categories: dict[str, str] = {}
        complaints: list[str] = []
        suggestions: list[str] = []
        positive_comments: list[str] = []

        # Cleanliness
        if any(w in lower for w in ("wasn't clean", "not clean", "dirty", "stain", "dust")):
            categories["cleanliness"] = "negative"
            complaints.append("Room cleanliness did not meet expectations")
            suggestions.append("Strengthen housekeeping inspection before check-in")
        elif "clean" in lower or "spotless" in lower or "tidy" in lower:
            categories["cleanliness"] = "positive"
            positive_comments.append("Room was clean")

        # Staff
        if any(w in lower for w in ("rude", "unhelpful", "staff was slow", "staff were slow")):
            categories["staff"] = "negative"
            complaints.append("Staff responsiveness needed improvement")
        elif any(w in lower for w in ("staff", "helpful", "friendly", "polite", "courteous")):
            categories["staff"] = "positive"
            positive_comments.append("Staff were helpful and welcoming")

        # Food
        if any(
            w in lower
            for w in (
                "food wasn't great",
                "food was bad",
                "food quality could have been better",
                "limited breakfast",
                "cold food",
                "food could have been better",
                "variety",
                "tasteless",
            )
        ):
            categories["food"] = "negative"
            complaints.append("Food quality and variety could be improved")
            suggestions.append("Improve food quality and menu variety")
        elif any(w in lower for w in ("food was great", "food was good", "delicious", "great breakfast")):
            categories["food"] = "positive"
            positive_comments.append("Enjoyed the food")
        elif "food" in lower or "breakfast" in lower:
            categories["food"] = "neutral"

        # Room / AC
        has_ac_mention = bool(re.search(r"\b(ac|a/c|air conditioning)\b", lower))
        if has_ac_mention and any(
            w in lower for w in ("wasn't working", "not working", "broken", "warm air", "issue", "problem")
        ) or any(
            w in lower for w in ("noisy", "room wasn't")
        ):
            categories["room"] = "negative"
            if has_ac_mention:
                complaints.append("Air conditioning was not working properly")
                suggestions.append("Inspect and maintain room AC units")
            else:
                complaints.append("Room condition fell below expectations")
                suggestions.append("Improve room maintenance checks")
        elif any(w in lower for w in ("room was good", "room was great", "room was comfortable", "spacious room")):
            categories["room"] = "positive"
            positive_comments.append("Comfortable room")

        # Check-in / Facilities
        if "check-in" in lower or "checkin" in lower:
            if any(w in lower for w in ("slow check-in", "delayed check-in", "long wait")):
                categories["checkin"] = "negative"
                complaints.append("Check-in process had delays")
            else:
                categories["checkin"] = "positive"
                positive_comments.append("Smooth check-in experience")

        if any(w in lower for w in ("wifi", "wi-fi", "pool", "gym", "parking")):
            if any(w in lower for w in ("slow wifi", "no wifi", "pool closed", "broken")):
                categories["facilities"] = "negative"
                complaints.append("Hotel facilities had maintenance or connectivity issues")
            else:
                categories["facilities"] = "positive"

        if neg_hits > 0 and pos_hits > 0:
            overall_sentiment = "mixed"
            score = 3
        elif neg_hits > 0:
            overall_sentiment = "negative"
            score = 2 if neg_hits == 1 else 1
        elif pos_hits > 0:
            overall_sentiment = "positive"
            score = 5 if pos_hits >= 2 else 4
        else:
            overall_sentiment = "neutral"
            score = 3

        serious_complaint = bool(
            (has_ac_mention and neg_hits > 0)
            or any(
                re.search(rf"\b{re.escape(w)}\b", lower)
                for w in ("dirty", "wasn't clean", "not clean", "broken", "rude", "terrible", "bug", "mold")
            )
        )

        if overall_sentiment == "positive":
            summary = (
                "Guest reported a very positive stay"
                + (f" ({', '.join(positive_comments[:2])})." if positive_comments else ".")
            )
        elif overall_sentiment == "negative":
            summary = (
                "Guest reported dissatisfaction during the stay"
                + (f" regarding {', '.join(complaints[:2])}." if complaints else ".")
            )
        elif overall_sentiment == "mixed":
            summary = (
                "Guest had a mixed experience: "
                + (f"appreciated {', '.join(positive_comments[:1])}" if positive_comments else "noted positive aspects")
                + (f", but raised concerns about {', '.join(complaints[:2])}." if complaints else ".")
            )
        else:
            summary = "Guest provided brief neutral feedback with no major issues reported."

        return {
            "overall_sentiment": overall_sentiment,
            "satisfaction_score": score,
            "categories": categories,
            "complaints": complaints,
            "suggestions": suggestions,
            "positive_comments": positive_comments,
            "summary": summary,
            "confidence": 0.9 if combined else 0.5,
            "unresolved_serious_complaint": serious_complaint,
        }
