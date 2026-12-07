"""Analytics aggregation service for dashboard KPIs, sentiment breakdown, and trends."""

from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import Call, FeedbackRecord, WhatsAppMessage
from app.models.enums import ACTIVE_CALL_STATUSES, CallStatus, WhatsAppStatus
from app.schemas import (
    AnalyticsOverviewOut,
    CallTrendPoint,
    SentimentDistributionItem,
)


class AnalyticsService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_overview(self) -> AnalyticsOverviewOut:
        calls = (await self.db.execute(select(Call))).scalars().all()
        feedbacks = (await self.db.execute(select(FeedbackRecord))).scalars().all()
        wa_msgs = (await self.db.execute(select(WhatsAppMessage))).scalars().all()

        total_calls = len(calls)
        completed_calls = sum(1 for c in calls if c.status == CallStatus.COMPLETED.value)
        active_set = {s.value for s in ACTIVE_CALL_STATUSES}
        in_progress_calls = sum(1 for c in calls if c.status in active_set)
        failed_calls = sum(
            1
            for c in calls
            if c.status
            in {
                CallStatus.FAILED.value,
                CallStatus.BUSY.value,
                CallStatus.NO_ANSWER.value,
            }
        )

        durations = [c.duration_seconds for c in calls if c.duration_seconds is not None and c.duration_seconds > 0]
        avg_duration = round(sum(durations) / len(durations), 1) if durations else 0.0
        completion_rate = round((completed_calls / total_calls) * 100.0, 1) if total_calls else 0.0

        positive_fb = sum(1 for f in feedbacks if f.overall_sentiment == "positive")
        negative_fb = sum(1 for f in feedbacks if f.overall_sentiment == "negative")
        neutral_fb = sum(1 for f in feedbacks if f.overall_sentiment == "neutral")
        mixed_fb = sum(1 for f in feedbacks if f.overall_sentiment == "mixed")

        avg_score = (
            round(sum(f.satisfaction_score for f in feedbacks) / len(feedbacks), 2)
            if feedbacks
            else 0.0
        )

        wa_sent = sum(
            1
            for w in wa_msgs
            if w.status
            in {
                WhatsAppStatus.ENQUEUED.value,
                WhatsAppStatus.SENT.value,
                WhatsAppStatus.DELIVERED.value,
                WhatsAppStatus.READ.value,
            }
        )
        wa_delivered = sum(
            1
            for w in wa_msgs
            if w.status in {WhatsAppStatus.DELIVERED.value, WhatsAppStatus.READ.value}
        )
        wa_failed = sum(1 for w in wa_msgs if w.status == WhatsAppStatus.FAILED.value)
        wa_total_attempted = wa_sent + wa_failed
        wa_rate = (
            round((wa_delivered / wa_total_attempted) * 100.0, 1)
            if wa_total_attempted
            else 0.0
        )

        return AnalyticsOverviewOut(
            total_calls=total_calls,
            completed_calls=completed_calls,
            in_progress_calls=in_progress_calls,
            failed_calls=failed_calls,
            positive_feedback=positive_fb,
            negative_feedback=negative_fb,
            neutral_feedback=neutral_fb,
            mixed_feedback=mixed_fb,
            average_satisfaction_score=avg_score,
            call_completion_rate=completion_rate,
            average_call_duration_seconds=avg_duration,
            whatsapp_sent=wa_sent,
            whatsapp_delivered=wa_delivered,
            whatsapp_failed=wa_failed,
            whatsapp_delivery_rate=wa_rate,
        )

    async def get_sentiment_distribution(self) -> list[SentimentDistributionItem]:
        feedbacks = (await self.db.execute(select(FeedbackRecord))).scalars().all()
        total = len(feedbacks)
        counts = {"positive": 0, "mixed": 0, "neutral": 0, "negative": 0}
        for fb in feedbacks:
            counts[fb.overall_sentiment] = counts.get(fb.overall_sentiment, 0) + 1

        return [
            SentimentDistributionItem(
                sentiment=key,
                count=val,
                percentage=round((val / total) * 100.0, 1) if total else 0.0,
            )
            for key, val in counts.items()
        ]

    async def get_call_trends(self) -> list[CallTrendPoint]:
        calls = (
            await self.db.execute(select(Call).order_by(Call.created_at.asc()))
        ).scalars().all()
        feedback_by_call = {
            fb.call_id: fb
            for fb in (await self.db.execute(select(FeedbackRecord))).scalars().all()
        }

        buckets: dict[str, dict] = defaultdict(
            lambda: {
                "total": 0,
                "completed": 0,
                "positive": 0,
                "negative": 0,
                "scores": [],
            }
        )
        for c in calls:
            day = c.created_at.date().isoformat()
            b = buckets[day]
            b["total"] += 1
            if c.status == CallStatus.COMPLETED.value:
                b["completed"] += 1
            fb = feedback_by_call.get(c.id)
            if fb:
                b["scores"].append(fb.satisfaction_score)
                if fb.overall_sentiment == "positive":
                    b["positive"] += 1
                elif fb.overall_sentiment == "negative":
                    b["negative"] += 1

        points: list[CallTrendPoint] = []
        for day in sorted(buckets.keys()):
            b = buckets[day]
            scores = b["scores"]
            points.append(
                CallTrendPoint(
                    date=day,
                    total_calls=b["total"],
                    completed_calls=b["completed"],
                    positive_calls=b["positive"],
                    negative_calls=b["negative"],
                    avg_satisfaction=round(sum(scores) / len(scores), 2) if scores else None,
                )
            )
        return points
