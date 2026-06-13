"""Dashboards Router"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.services.metric_service import MetricService
from app.services.report_service import ReportService

router = APIRouter()


@router.get("/overview")
async def get_dashboard_overview(db: AsyncSession = Depends(get_db)):
    """Get comprehensive dashboard overview."""
    metric_service = MetricService(db)
    report_service = ReportService()

    daily = await metric_service.get_daily_stats()
    engagement = await metric_service.get_engagement_metrics(7)
    revenue = await metric_service.get_revenue_metrics(30)
    realtime = await metric_service.get_realtime_counters()

    return {
        "realtime": realtime,
        "today": daily,
        "engagement_7d": engagement,
        "revenue_30d": revenue
    }


@router.get("/executive")
async def get_executive_summary(db: AsyncSession = Depends(get_db)):
    """Get executive summary report."""
    metric_service = MetricService(db)
    report_service = ReportService()
    summary = await report_service.generate_executive_summary(metric_service)
    return summary


@router.get("/growth")
async def get_growth_dashboard(days: int = Query(30, ge=1, le=365), db: AsyncSession = Depends(get_db)):
    """Get growth dashboard."""
    metric_service = MetricService(db)
    report_service = ReportService()
    growth = await report_service.generate_growth_report(metric_service, days)
    return growth


@router.get("/content")
async def get_content_dashboard(days: int = Query(7, ge=1, le=90), db: AsyncSession = Depends(get_db)):
    """Get content performance dashboard."""
    metric_service = MetricService(db)
    report_service = ReportService()
    content = await report_service.generate_content_report(metric_service, days)
    return content
