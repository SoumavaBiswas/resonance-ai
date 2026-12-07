"""Idempotent demo seed data generator for initial SaaS dashboard experience."""

from datetime import timedelta
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import utc_now
from app.integrations.whatsapp.base import format_review_message
from app.models.entities import (
    Call,
    ConversationMessage,
    ConversationSession,
    FeedbackRecord,
    Guest,
    LLMUsageLog,
    WhatsAppMessage,
)
from app.models.enums import CallStatus, ConversationState, WhatsAppStatus


async def seed_demo_data_if_empty(db: AsyncSession) -> int:
    """Seed realistic hospitality demo calls when database is empty. Returns count seeded."""
    existing_count = int((await db.execute(select(func.count(Call.id)))).scalar_one() or 0)
    if existing_count > 0:
        return 0

    now = utc_now()
    samples = [
        {
            "guest_name": "Aarav Mehta",
            "phone": "+919820112233",
            "hotel": "Treebo Trend Lotus Suites, Bengaluru",
            "days_ago": 3,
            "status": CallStatus.COMPLETED.value,
            "scenario": "positive",
            "duration": 62,
            "sentiment": "positive",
            "score": 5,
            "categories": {"cleanliness": "positive", "staff": "positive", "room": "positive"},
            "complaints": [],
            "suggestions": [],
            "positives": ["Spotless room", "Very helpful front desk staff"],
            "summary": "Guest had an excellent stay and praised both cleanliness and attentive staff.",
            "eligible": True,
            "eligibility_reason": "Positive sentiment with score 5/5 and no unresolved complaints",
            "wa_status": WhatsAppStatus.DELIVERED.value,
            "transcript": [
                ("ai", "GREETING", "Hello! Am I speaking with Aarav Mehta?"),
                ("guest", "GREETING", "Yes, speaking."),
                ("ai", "CONSENT_CHECK", "Hi Aarav Mehta, this is an automated guest experience assistant calling on behalf of Treebo Trend Lotus Suites, Bengaluru. We hope you had a pleasant stay. Is this a convenient time for a quick conversation?"),
                ("guest", "CONSENT_CHECK", "Yes, sure."),
                ("ai", "OVERALL_FEEDBACK", "Wonderful! How was your overall experience during your stay?"),
                ("guest", "OVERALL_FEEDBACK", "The stay was excellent. The staff were very helpful and the room was clean."),
                ("ai", "FOLLOW_UP", "That's wonderful to hear! Is there anything else you'd like to share?"),
                ("guest", "FOLLOW_UP", "No, everything was great. Thanks!"),
                ("ai", "COMPLETED", "Thank you so much for sharing your feedback, Aarav Mehta. We truly appreciate your time and hope to welcome you back soon. Have a wonderful day!"),
            ],
        },
        {
            "guest_name": "Priya Nair",
            "phone": "+919845009911",
            "hotel": "Grand Meridian Residency, Pune",
            "days_ago": 2,
            "status": CallStatus.COMPLETED.value,
            "scenario": "negative",
            "duration": 84,
            "sentiment": "negative",
            "score": 2,
            "categories": {"cleanliness": "negative", "room": "negative"},
            "complaints": [
                "Room cleanliness did not meet expectations",
                "Air conditioning was not working properly",
            ],
            "suggestions": ["Inspect room AC units and housekeeping before check-in"],
            "positives": [],
            "summary": "Guest reported poor room cleanliness and malfunctioning air conditioning.",
            "eligible": False,
            "eligibility_reason": "Overall sentiment is 'negative' and unresolved complaints exist",
            "wa_status": None,
            "transcript": [
                ("ai", "GREETING", "Hello! Am I speaking with Priya Nair?"),
                ("guest", "GREETING", "Yes, this is Priya."),
                ("ai", "CONSENT_CHECK", "Hi Priya Nair, this is an automated guest experience assistant calling on behalf of Grand Meridian Residency, Pune. We hope you had a pleasant stay. Is this a convenient time for a quick conversation?"),
                ("guest", "CONSENT_CHECK", "Go ahead."),
                ("ai", "OVERALL_FEEDBACK", "Wonderful! How was your overall experience during your stay?"),
                ("guest", "OVERALL_FEEDBACK", "The room wasn't clean and the AC wasn't working."),
                ("ai", "FOLLOW_UP", "I'm sorry your experience wasn't up to expectations. Could you tell me a little more about what went wrong? Your feedback will help the hotel improve."),
                ("guest", "FOLLOW_UP", "The bathroom floor was dusty and the AC kept blowing warm air all night."),
                ("ai", "COMPLETED", "Thank you so much for sharing your feedback, Priya Nair. We truly appreciate your time and hope to welcome you back soon. Have a wonderful day!"),
            ],
        },
        {
            "guest_name": "Rohan Kapoor",
            "phone": "+919811223344",
            "hotel": "Azure Bay Boutique Hotel, Goa",
            "days_ago": 1,
            "status": CallStatus.COMPLETED.value,
            "scenario": "mixed",
            "duration": 71,
            "sentiment": "mixed",
            "score": 3,
            "categories": {"staff": "positive", "food": "negative"},
            "complaints": ["Breakfast variety and food quality could be improved"],
            "suggestions": ["Expand breakfast options and keep hot items warm"],
            "positives": ["Staff were warm and welcoming"],
            "summary": "Guest appreciated helpful staff but was disappointed with breakfast quality.",
            "eligible": False,
            "eligibility_reason": "Overall sentiment is 'mixed', must be 'positive'",
            "wa_status": None,
            "transcript": [
                ("ai", "GREETING", "Hello! Am I speaking with Rohan Kapoor?"),
                ("guest", "GREETING", "Yes, speaking."),
                ("ai", "CONSENT_CHECK", "Hi Rohan Kapoor, this is an automated guest experience assistant calling on behalf of Azure Bay Boutique Hotel, Goa. We hope you had a pleasant stay. Is this a convenient time for a quick conversation?"),
                ("guest", "CONSENT_CHECK", "Yes, I have a minute."),
                ("ai", "OVERALL_FEEDBACK", "Wonderful! How was your overall experience during your stay?"),
                ("guest", "OVERALL_FEEDBACK", "The staff were great, but the food quality could have been better."),
                ("ai", "FOLLOW_UP", "I'm glad you enjoyed the staff. I'm sorry to hear about the food. Was it the food quality, variety, or something else that could have been better?"),
                ("guest", "FOLLOW_UP", "Mostly breakfast variety and the coffee was cold. Otherwise fine."),
                ("ai", "COMPLETED", "Thank you so much for sharing your feedback, Rohan Kapoor. We truly appreciate your time and hope to welcome you back soon. Have a wonderful day!"),
            ],
        },
        {
            "guest_name": "Ananya Sharma",
            "phone": "+919900445566",
            "hotel": "Treebo Trend Lotus Suites, Bengaluru",
            "days_ago": 0,
            "status": CallStatus.COMPLETED.value,
            "scenario": "positive",
            "duration": 55,
            "sentiment": "positive",
            "score": 5,
            "categories": {"checkin": "positive", "cleanliness": "positive", "staff": "positive"},
            "complaints": [],
            "suggestions": [],
            "positives": ["Smooth check-in", "Clean linen and courteous staff"],
            "summary": "Guest enjoyed a smooth check-in, clean room, and courteous service.",
            "eligible": True,
            "eligibility_reason": "Positive sentiment with score 5/5 and no unresolved complaints",
            "wa_status": WhatsAppStatus.READ.value,
            "transcript": [
                ("ai", "GREETING", "Hello! Am I speaking with Ananya Sharma?"),
                ("guest", "GREETING", "Yes, speaking."),
                ("ai", "CONSENT_CHECK", "Hi Ananya Sharma, this is an automated guest experience assistant calling on behalf of Treebo Trend Lotus Suites, Bengaluru. We hope you had a pleasant stay. Is this a convenient time for a quick conversation?"),
                ("guest", "CONSENT_CHECK", "Sure!"),
                ("ai", "OVERALL_FEEDBACK", "Wonderful! How was your overall experience during your stay?"),
                ("guest", "OVERALL_FEEDBACK", "Check-in was super smooth, room was spotless, and staff were lovely."),
                ("ai", "FOLLOW_UP", "That's wonderful to hear! Is there anything else you'd like to share?"),
                ("guest", "FOLLOW_UP", "Nothing else, keep up the good work!"),
                ("ai", "COMPLETED", "Thank you so much for sharing your feedback, Ananya Sharma. We truly appreciate your time and hope to welcome you back soon. Have a wonderful day!"),
            ],
        },
        {
            "guest_name": "Vikram Desai",
            "phone": "+919765432109",
            "hotel": "Grand Meridian Residency, Pune",
            "days_ago": 1,
            "status": CallStatus.NO_ANSWER.value,
            "scenario": "no_answer",
            "duration": 0,
            "sentiment": None,
            "score": None,
            "transcript": [],
        },
    ]

    for idx, s in enumerate(samples):
        ts = now - timedelta(days=s["days_ago"], hours=idx * 2 + 1)
        guest = Guest(
            name=s["guest_name"],
            phone_number=s["phone"],
            preferred_language="en",
            last_hotel_name=s["hotel"],
        )
        db.add(guest)
        await db.flush()

        review_url = "https://g.page/r/example-hotel/review"
        call = Call(
            guest_id=guest.id,
            guest_name=s["guest_name"],
            phone_number=s["phone"],
            hotel_name=s["hotel"],
            preferred_language="en",
            review_url=review_url,
            consent_given=True,
            consent_timestamp=ts,
            whatsapp_consent=True,
            status=s["status"],
            is_simulated=True,
            simulation_scenario=s["scenario"],
            telephony_provider="mock",
            exotel_call_sid=f"mock_exo_seed_{uuid.uuid4().hex[:10]}",
            recording_url=(
                f"mock://recordings/seed_{idx}.wav"
                if s["status"] == CallStatus.COMPLETED.value
                else None
            ),
            started_at=ts,
            ended_at=ts + timedelta(seconds=s["duration"]),
            duration_seconds=s["duration"],
            failure_reason="Ring timeout" if s["status"] == CallStatus.NO_ANSWER.value else None,
            created_at=ts,
            updated_at=ts,
        )
        db.add(call)
        await db.flush()

        session_state = (
            ConversationState.COMPLETED.value
            if s["status"] == CallStatus.COMPLETED.value
            else ConversationState.FAILED.value
        )
        session = ConversationSession(
            call_id=call.id,
            state=session_state,
            detected_language="en",
            turn_count=len(s["transcript"]),
            covered_topics=list(s.get("categories", {}).keys()),
            llm_provider="mock",
            llm_model="mock-hospitality-v1",
            started_at=ts,
            ended_at=ts + timedelta(seconds=s["duration"]),
            created_at=ts,
            updated_at=ts,
        )
        db.add(session)
        await db.flush()

        for seq, (speaker, st, content) in enumerate(s["transcript"], start=1):
            db.add(
                ConversationMessage(
                    session_id=session.id,
                    call_id=call.id,
                    speaker=speaker,
                    sequence_number=seq,
                    content=content,
                    state_at_turn=st,
                    detected_language="en",
                    stt_confidence=0.97 if speaker == "guest" else None,
                    timestamp=ts + timedelta(seconds=seq * 6),
                )
            )

        if s["sentiment"]:
            fb = FeedbackRecord(
                call_id=call.id,
                guest_id=guest.id,
                overall_sentiment=s["sentiment"],
                satisfaction_score=s["score"],
                categories=s["categories"],
                complaints=s["complaints"],
                suggestions=s["suggestions"],
                positive_comments=s["positives"],
                summary=s["summary"],
                confidence=0.93,
                unresolved_serious_complaint=bool(s["complaints"]),
                review_eligible=s["eligible"],
                eligibility_reason=s["eligibility_reason"],
                created_at=ts,
                updated_at=ts,
            )
            db.add(fb)
            await db.flush()

            db.add(
                LLMUsageLog(
                    call_id=call.id,
                    provider="mock",
                    model="mock-hospitality-v1",
                    operation="feedback_extraction",
                    prompt_tokens=180,
                    completion_tokens=95,
                    total_tokens=275,
                    latency_ms=41.0,
                    success=True,
                    created_at=ts,
                )
            )

            if s.get("wa_status"):
                db.add(
                    WhatsAppMessage(
                        call_id=call.id,
                        guest_id=guest.id,
                        feedback_id=fb.id,
                        idempotency_key=f"wa_review:{call.id}",
                        provider="mock",
                        destination_phone=s["phone"],
                        message_content=format_review_message(review_url),
                        review_url=review_url,
                        gupshup_message_id=f"mock_gs_seed_{uuid.uuid4().hex[:10]}",
                        status=s["wa_status"],
                        sent_at=ts + timedelta(seconds=s["duration"] + 3),
                        delivered_at=ts + timedelta(seconds=s["duration"] + 5),
                        read_at=(
                            ts + timedelta(minutes=8)
                            if s["wa_status"] == WhatsAppStatus.READ.value
                            else None
                        ),
                        created_at=ts,
                        updated_at=ts,
                    )
                )

    await db.commit()
    return len(samples)
