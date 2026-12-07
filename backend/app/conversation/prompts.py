"""Hospitality conversation prompt templates and structured extraction prompts."""

from app.conversation.context_manager import ConversationContext
from app.models.enums import ConversationState


def greeting_line(guest_name: str) -> str:
    return f"Hello! Am I speaking with {guest_name}?"


def consent_check_line(guest_name: str, hotel_name: str) -> str:
    hotel_label = hotel_name.strip() if hotel_name and hotel_name.strip() else "our hotel"
    return (
        f"Hi {guest_name}, this is an automated guest experience assistant calling on behalf of "
        f"{hotel_label}. We hope you had a pleasant stay. Is this a convenient time for a quick conversation?"
    )


def overall_feedback_line() -> str:
    return "Wonderful! How was your overall experience during your stay?"


def busy_closing_line() -> str:
    return "Of course. We apologize for the inconvenience. Thank you for your time."


def wrong_person_closing_line() -> str:
    return "I apologize for the mix-up. Thank you for your time, and have a good day."


def silence_reprompt_line(state: ConversationState) -> str:
    if state == ConversationState.GREETING:
        return "Hello? Can you hear me clearly?"
    return "I didn't catch that. Are you still there?"


def no_response_closing_line() -> str:
    return "It seems we're having trouble connecting. We'll let you go for now. Thank you!"


def final_closing_line(guest_name: str) -> str:
    return (
        f"Thank you so much for sharing your feedback, {guest_name}. "
        "We truly appreciate your time and hope to welcome you back soon. Have a wonderful day!"
    )


def build_conversational_system_prompt(ctx: ConversationContext, next_state: ConversationState) -> str:
    covered = ", ".join(ctx.covered_topics) if ctx.covered_topics else "none yet"
    stay_note = f"\nStay context: {ctx.stay_context}" if ctx.stay_context else ""
    return (
        "You are a polite, empathetic, concise hotel customer experience voice assistant.\n"
        f"Guest name: {ctx.guest_name}\n"
        f"Hotel name: {ctx.hotel_name}\n"
        f"Preferred language: {ctx.preferred_language}\n"
        f"CURRENT_STATE: {next_state.value}\n"
        f"Topics already mentioned by guest (DO NOT ask again about these unless clarifying a complaint): {covered}"
        f"{stay_note}\n\n"
        "Guidelines:\n"
        "1. Keep responses natural, warm, and under 2 sentences (ideal for spoken voice).\n"
        "2. Acknowledge specific positives and negatives the guest already mentioned.\n"
        "3. Ask ONE contextual follow-up question based on what the guest said, or ask if there is anything else.\n"
        "4. NEVER promise refunds, compensation, or claim an issue has already been resolved.\n"
        "5. Do not repeat questions from a rigid survey checklist."
    )


def build_feedback_extraction_system_prompt() -> str:
    return (
        "You are a hospitality quality analyst. Extract structured feedback from the phone call transcript.\n"
        "Return ONLY valid JSON matching this exact schema:\n"
        "{\n"
        '  "overall_sentiment": "positive" | "neutral" | "negative" | "mixed",\n'
        '  "satisfaction_score": integer 1 to 5,\n'
        '  "categories": {\n'
        '    "cleanliness": "positive"|"neutral"|"negative" (optional),\n'
        '    "staff": "positive"|"neutral"|"negative" (optional),\n'
        '    "food": "positive"|"neutral"|"negative" (optional),\n'
        '    "room": "positive"|"neutral"|"negative" (optional),\n'
        '    "checkin": "positive"|"neutral"|"negative" (optional),\n'
        '    "facilities": "positive"|"neutral"|"negative" (optional)\n'
        "  },\n"
        '  "complaints": [string],\n'
        '  "suggestions": [string],\n'
        '  "positive_comments": [string],\n'
        '  "summary": string,\n'
        '  "confidence": float between 0.0 and 1.0,\n'
        '  "unresolved_serious_complaint": boolean\n'
        "}\n\n"
        "Strict rules:\n"
        "- Do NOT fabricate complaints, comments, or category ratings the guest did not mention.\n"
        "- Omit categories that were never discussed.\n"
        "- Set unresolved_serious_complaint=true if the guest reported cleanliness, AC/room, safety, billing, or staff rudeness issues."
    )
