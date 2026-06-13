"""Metric Service - Real-time and aggregated metrics"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, update, text
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional, Any
import logging

logger = logging.getLogger(__name__)


class MetricService:
    """Computes and queries real-time and aggregated metrics."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_realtime_counters(self) -> Dict[str, Any]:
        """Get all real-time counters."""
        from app.models.metric import RealtimeCounter

        result = await self.db.execute(select(RealtimeCounter))
        counters = result.scalars().all()

        return {
            c.counter_name: c.counter_value
            for c in counters
        }

    async def increment_counter(self, counter_name: str, amount: int = 1) -> int:
        """Increment a real-time counter."""
        from app.models.metric import RealtimeCounter

        result = await self.db.execute(
            select(RealtimeCounter).where(RealtimeCounter.counter_name == counter_name)
        )
        counter = result.scalar_one_or_none()

        if counter:
            counter.counter_value += amount
            counter.last_updated = datetime.now(timezone.utc)
        else:
            counter = RealtimeCounter(counter_name=counter_name, counter_value=amount)
            self.db.add(counter)

        await self.db.flush()
        return counter.counter_value

    async def get_active_users(self, minutes: int = 5) -> int:
        """Get count of users active in the last N minutes."""
        from app.models.event import AnalyticsEvent

        cutoff = datetime.now(timezone.utc) - timedelta(minutes=minutes)
        result = await self.db.execute(
            select(func.count(func.distinct(AnalyticsEvent.user_id)))
            .where(AnalyticsEvent.created_at >= cutoff)
        )
        return result.scalar() or 0

    async def get_daily_stats(self, date: Optional[datetime] = None) -> Dict[str, Any]:
        """Get comprehensive daily statistics."""
        if not date:
            date = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)

        tomorrow = date + timedelta(days=1)
        from app.models.event import AnalyticsEvent

        # Total users
        total_users_result = await self.db.execute(text("SELECT COUNT(*) FROM users"))
        total_users = total_users_result.scalar() or 0

        # Active users
        active_result = await self.db.execute(
            select(func.count(func.distinct(AnalyticsEvent.user_id)))
            .where(
                and_(
                    AnalyticsEvent.created_at >= date,
                    AnalyticsEvent.created_at < tomorrow
                )
            )
        )
        active_users = active_result.scalar() or 0

        # New users
        new_users_result = await self.db.execute(
            text("SELECT COUNT(*) FROM users WHERE created_at >= :date AND created_at < :tomorrow"),
            {"date": date, "tomorrow": tomorrow}
        )
        new_users = new_users_result.scalar() or 0

        # Posts created
        posts_result = await self.db.execute(
            select(func.count())
            .where(
                and_(
                    AnalyticsEvent.event_type == "post_created",
                    AnalyticsEvent.created_at >= date,
                    AnalyticsEvent.created_at < tomorrow
                )
            )
        )
        posts_created = posts_result.scalar() or 0

        # Likes
        likes_result = await self.db.execute(
            select(func.count())
            .where(
                and_(
                    AnalyticsEvent.event_type == "post_liked",
                    AnalyticsEvent.created_at >= date,
                    AnalyticsEvent.created_at < tomorrow
                )
            )
        )
        likes = likes_result.scalar() or 0

        # Comments
        comments_result = await self.db.execute(
            select(func.count())
            .where(
                and_(
                    AnalyticsEvent.event_type == "comment_created",
                    AnalyticsEvent.created_at >= date,
                    AnalyticsEvent.created_at < tomorrow
                )
            )
        )
        comments = comments_result.scalar() or 0

        return {
            "date": date.strftime("%Y-%m-%d"),
            "total_users": total_users,
            "active_users": active_users,
            "new_users": new_users,
            "posts_created": posts_created,
            "likes": likes,
            "comments": comments,
            "engagement_rate": round((likes + comments) / max(active_users, 1), 2)
        }

    async def get_growth_metrics(self, days: int = 30) -> Dict[str, Any]:
        """Get user growth metrics over time."""
        today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        start = today - timedelta(days=days)

        from app.models.event import AnalyticsEvent

        # Daily active users over time
        dau_result = await self.db.execute(
            select(
                func.date(AnalyticsEvent.created_at).label("day"),
                func.count(func.distinct(AnalyticsEvent.user_id)).label("dau")
            )
            .where(AnalyticsEvent.created_at >= start)
            .group_by("day")
            .order_by("day")
        )
        dau = [{"date": str(row[0]), "dau": row[1]} for row in dau_result.all()]

        # Weekly active users
        wau_result = await self.db.execute(
            select(func.count(func.distinct(AnalyticsEvent.user_id)))
            .where(AnalyticsEvent.created_at >= today - timedelta(days=7))
        )
        wau = wau_result.scalar() or 0

        # Monthly active users
        mau_result = await self.db.execute(
            select(func.count(func.distinct(AnalyticsEvent.user_id)))
            .where(AnalyticsEvent.created_at >= today - timedelta(days=30))
        )
        mau = mau_result.scalar() or 0

        return {
            "dau_trend": dau,
            "wau": wau,
            "mau": mau,
            "dau_mau_ratio": round(dau[-1]["dau"] / max(mau, 1), 4) if dau else 0,
            "period_days": days
        }

    async def get_engagement_metrics(self, days: int = 7) -> Dict[str, Any]:
        """Get user engagement metrics."""
        today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        start = today - timedelta(days=days)
        from app.models.event import AnalyticsEvent

        # Average session duration
        session_result = await self.db.execute(
            select(func.avg(AnalyticsEvent.duration_ms))
            .where(
                and_(
                    AnalyticsEvent.event_type == "session_end",
                    AnalyticsEvent.created_at >= start,
                    AnalyticsEvent.duration_ms.isnot(None)
                )
            )
        )
        avg_session_ms = session_result.scalar() or 0

        # Screens per session
        screens_result = await self.db.execute(
            select(func.avg(AnalyticsEvent.event_data["screens_viewed"].as_float()))
            .where(
                and_(
                    AnalyticsEvent.event_type == "session_end",
                    AnalyticsEvent.created_at >= start
                )
            )
        )
        avg_screens = screens_result.scalar() or 0

        # Bounce rate (single-screen sessions)
        total_sessions_result = await self.db.execute(
            select(func.count())
            .where(
                and_(
                    AnalyticsEvent.event_type == "session_end",
                    AnalyticsEvent.created_at >= start
                )
            )
        )
        total_sessions = total_sessions_result.scalar() or 1

        bounce_result = await self.db.execute(
            select(func.count())
            .where(
                and_(
                    AnalyticsEvent.event_type == "session_end",
                    AnalyticsEvent.created_at >= start,
                    AnalyticsEvent.event_data["screens_viewed"].as_integer() == 1
                )
            )
        )
        bounce_sessions = bounce_result.scalar() or 0

        return {
            "avg_session_duration_ms": round(avg_session_ms),
            "avg_session_duration_min": round(avg_session_ms / 60000, 1),
            "avg_screens_per_session": round(avg_screens, 1) if avg_screens else 0,
            "bounce_rate": round(bounce_sessions / total_sessions, 4),
            "total_sessions": total_sessions,
            "period_days": days
        }

    async def get_top_content(self, content_type: str = "post", limit: int = 10, days: int = 7) -> List[Dict[str, Any]]:
        """Get top-performing content by engagement."""
        today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        start = today - timedelta(days=days)
        from app.models.event import AnalyticsEvent

        if content_type == "post":
            result = await self.db.execute(
                select(
                    AnalyticsEvent.event_data["post_id"].as_integer().label("post_id"),
                    func.count().label("views")
                )
                .where(
                    and_(
                        AnalyticsEvent.event_type == "post_viewed",
                        AnalyticsEvent.created_at >= start
                    )
                )
                .group_by("post_id")
                .order_by(text("views DESC"))
                .limit(limit)
            )
            return [
                {"post_id": row[0], "views": row[1]}
                for row in result.all()
            ]

        return []

    async def get_revenue_metrics(self, days: int = 30) -> Dict[str, Any]:
        """Get revenue and monetization metrics."""
        today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        start = today - timedelta(days=days)
        from app.models.event import AnalyticsEvent

        # Total top-ups
        topup_result = await self.db.execute(
            select(
                func.count(),
                func.sum(AnalyticsEvent.event_data["amount"].as_float())
            )
            .where(
                and_(
                    AnalyticsEvent.event_type == "wallet_topup",
                    AnalyticsEvent.created_at >= start
                )
            )
        )
        topup_row = topup_result.one()
        topup_count = topup_row[0] or 0
        topup_amount = topup_row[1] or 0

        # Total spends
        spend_result = await self.db.execute(
            select(
                func.count(),
                func.sum(AnalyticsEvent.event_data["amount"].as_float())
            )
            .where(
                and_(
                    AnalyticsEvent.event_type == "wallet_spend",
                    AnalyticsEvent.created_at >= start
                )
            )
        )
        spend_row = spend_result.one()
        spend_count = spend_row[0] or 0
        spend_amount = spend_row[1] or 0

        return {
            "topup_count": topup_count,
            "topup_amount": round(topup_amount, 2) if topup_amount else 0,
            "spend_count": spend_count,
            "spend_amount": round(spend_amount, 2) if spend_amount else 0,
            "arpu": round(spend_amount / max(topup_count, 1), 2),
            "period_days": days
        }
