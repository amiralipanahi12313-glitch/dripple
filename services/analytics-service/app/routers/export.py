"""Data Export Router"""

from fastapi import APIRouter, Depends, Query, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
import io
from app.database import get_db
from app.services.metric_service import MetricService
from app.services.report_service import ReportService
from app.services.export_service import ExportService

router = APIRouter()


@router.get("/json")
async def export_json(
    report_type: str = Query("daily", regex="^(daily|growth|engagement|revenue|executive)$"),
    db: AsyncSession = Depends(get_db)
):
    """Export report as JSON."""
    metric_service = MetricService(db)
    report_service = ReportService()
    export_service = ExportService()

    if report_type == "daily":
        data = await metric_service.get_daily_stats()
    elif report_type == "growth":
        data = await metric_service.get_growth_metrics()
    elif report_type == "engagement":
        data = await metric_service.get_engagement_metrics()
    elif report_type == "revenue":
        data = await metric_service.get_revenue_metrics()
    elif report_type == "executive":
        data = await report_service.generate_executive_summary(metric_service)

    json_str = await export_service.export_json(data)
    return StreamingResponse(
        io.StringIO(json_str),
        media_type="application/json",
        headers={"Content-Disposition": f"attachment; filename=dripple_{report_type}.json"}
    )


@router.get("/csv")
async def export_csv(
    report_type: str = Query("daily", regex="^(daily|top_content)$"),
    db: AsyncSession = Depends(get_db)
):
    """Export data as CSV."""
    metric_service = MetricService(db)
    export_service = ExportService()

    if report_type == "daily":
        data = await metric_service.get_daily_stats()
    elif report_type == "top_content":
        data = await metric_service.get_top_content()

    # Convert single dict to list for CSV
    if isinstance(data, dict):
        data = [data]

    csv_str = await export_service.export_csv(data)
    return StreamingResponse(
        io.StringIO(csv_str),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=dripple_export.csv"}
    )
