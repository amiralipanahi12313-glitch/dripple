"""Report Service - Generates structured reports"""

from typing import Dict, List, Any, Optional
from datetime import datetime, timezone, timedelta
import logging

logger = logging.getLogger(__name__)


class ReportService:
    """Generates analytics reports in various formats."""

    async def generate_executive_summary(self, metric_service) -> Dict[str, Any]:
        """Generate executive summary with key metrics."""
        daily = await metric_service.get_daily_stats()
        engagement = await metric_service.get_engagement_metrics(days=7)
        revenue = await metric_service.get_revenue_metrics(days=30)

        return {
            "report_type": "executive_summary",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "key_metrics": {
                "active_users_today": daily["active_users"],
                "new_users_today": daily["new_users"],
                "posts_today": daily["posts_created"],
                "engagement_rate": daily["engagement_rate"],
                "avg_session_minutes": engagement["avg_session_duration_min"],
                "bounce_rate": engagement["bounce_rate"],
                "monthly_revenue": revenue["spend_amount"]
            },
            "daily_stats": daily,
            "engagement": engagement,
            "revenue": revenue
        }

    async def generate_growth_report(self, metric_service, days: int = 30) -> Dict[str, Any]:
        """Generate user growth report."""
        growth = await metric_service.get_growth_metrics(days)
        daily = await metric_service.get_daily_stats()

        return {
            "report_type": "growth_report",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "period_days": days,
            "growth_metrics": growth,
            "current_stats": daily
        }

    async def generate_content_report(self, metric_service, days: int = 7) -> Dict[str, Any]:
        """Generate content performance report."""
        top_posts = await metric_service.get_top_content("post", limit=10, days=days)
        daily = await metric_service.get_daily_stats()

        return {
            "report_type": "content_report",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "period_days": days,
            "top_posts": top_posts,
            "total_posts": daily["posts_created"],
            "total_likes": daily["likes"],
            "total_comments": daily["comments"]
        }
