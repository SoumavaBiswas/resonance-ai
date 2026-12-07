"""Feedback retrieval endpoints."""

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AnyAuthenticatedUser, enforce_rate_limit
from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.models.entities import FeedbackRecord
from app.schemas import FeedbackRecordOut, PaginatedFeedbackOut

router = APIRouter(tags=["Feedback"], dependencies=[Depends(enforce_rate_limit)])


@router.get("/feedback", response_model=PaginatedFeedbackOut)
async def list_feedback(
    user: AnyAuthenticatedUser,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    sentiment: str | None = Query(default=None),
    review_eligible: bool | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> PaginatedFeedbackOut:
    stmt = select(FeedbackRecord)
    count_stmt = select(func.count(FeedbackRecord.id))
    filters = []
    if sentiment:
        filters.append(FeedbackRecord.overall_sentiment == sentiment)
    if review_eligible is not None:
        filters.append(FeedbackRecord.review_eligible == review_eligible)
    if filters:
        stmt = stmt.where(*filters)
        count_stmt = count_stmt.where(*filters)

    total = int((await db.execute(count_stmt)).scalar_one() or 0)
    rows = (
        await db.execute(
            stmt.order_by(FeedbackRecord.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    return PaginatedFeedbackOut(
        items=[FeedbackRecordOut.model_validate(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/feedback/{feedback_id}", response_model=FeedbackRecordOut)
async def get_feedback(
    feedback_id: uuid.UUID,
    user: AnyAuthenticatedUser,
    db: AsyncSession = Depends(get_db),
) -> FeedbackRecordOut:
    record = await db.get(FeedbackRecord, feedback_id)
    if record is None:
        raise NotFoundError(f"Feedback record {feedback_id} not found")
    return FeedbackRecordOut.model_validate(record)
