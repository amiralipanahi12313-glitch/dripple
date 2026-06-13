"""Real-time Metrics Router"""

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
from app.database import get_db
from app.services.metric_service import MetricService

router = APIRouter()


@router.get("/realtime")
async def get_realtime_metrics(db: AsyncSession = Depends(get_db)):
    """Get all real-time counters."""
    metric_service = MetricService(db)
    counters = await metric_service.get_realtime_counters()
    return {"realtime_counters": counters}


@router.get("/active-users")
async def get_active_users(minutes: int = Query(5, ge=1, le=60), db: AsyncSession = Depends(get_db)):
    """Get active users count."""
    metric_service = MetricService(db)
    count = await metric_service.get_active_users(minutes)
    return {"active_users": count, "period_minutes": minutes}


@router.get("/daily")
async def get_daily_stats(date: Optional[str] = Query(None), db: AsyncSession = Depends(get_db)):
    """Get daily statistics."""
    metric_service = MetricService(db)
    from datetime import datetime
    parsed_date = None
    if date:
        parsed_date = datetime.strptime(date, "%Y-%m-%d")
    stats = await metric_service.get_daily_stats(parsed_date)
    return stats


@router.get("/growth")
async def get_growth_metrics(days: int = Query(30, ge=1, le=365), db: AsyncSession = Depends(get_db)):
    """Get user growth metrics."""
    metric_service = MetricService(db)
    growth = await metric_service.get_growth_metrics(days)
    return growth


@router.get("/engagement")
async def get_engagement_metrics(days: int = Query(7, ge=1, le=90), db: AsyncSession = Depends(get_db)):
    """Get engagement metrics."""
    metric_service = MetricService(db)
    engagement = await metric_service.get_engagement_metrics(days)
    return engagement


@router.get("/top-content")
async def get_top_content(
    content_type: str = Query("post", regex="^(post|reel|story)$"),
    limit: int = Query(10, ge=1, le=50),
    days: int = Query(7, ge=1, le=90),
    db: AsyncSession = Depends(get_db)
):
    """Get top-performing content."""
    metric_service = MetricService(db)
    top = await metric_service.get_top_content(content_type, limit, days)
    return {"content_type": content_type, "top": top}


@router.get("/revenue")
async def get_revenue_metrics(days: int = Query(30, ge=1, le=365), db: AsyncSession = Depends(get_db)):
    """Get revenue metrics."""
    metric_service = MetricService(db)
    revenue = await metric_service.get_revenue_metrics(days)
    return revenue
