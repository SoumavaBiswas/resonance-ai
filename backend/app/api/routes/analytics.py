"""Analytics API routes."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AnyAuthenticatedUser, enforce_rate_limit
from app.core.database import get_db
from app.schemas import (
    AnalyticsOverviewOut,
    CallTrendPoint,
    SentimentDistributionItem,
)
from app.services.analytics_service import AnalyticsService

router = APIRouter(
    prefix="/analytics",
    tags=["Analytics"],
    dependencies=[Depends(enforce_rate_limit)],
)


@router.get("/overview", response_model=AnalyticsOverviewOut)
async def analytics_overview(
    user: AnyAuthenticatedUser,
    db: AsyncSession = Depends(get_db),
) -> AnalyticsOverviewOut:
    return await AnalyticsService(db).get_overview()


@router.get("/sentiment", response_model=list[SentimentDistributionItem])
async def analytics_sentiment(
    user: AnyAuthenticatedUser,
    db: AsyncSession = Depends(get_db),
) -> list[SentimentDistributionItem]:
    return await AnalyticsService(db).get_sentiment_distribution()


@router.get("/call-trends", response_model=list[CallTrendPoint])
async def analytics_call_trends(
    user: AnyAuthenticatedUser,
    db: AsyncSession = Depends(get_db),
) -> list[CallTrendPoint]:
    return await AnalyticsService(db).get_call_trends()
