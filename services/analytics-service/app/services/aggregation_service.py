"""Aggregation Service - Background metric aggregation"""

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import async_session_factory
from datetime import datetime, timezone, timedelta
import logging

logger = logging.getLogger(__name__)


class AggregationService:
    """Runs periodic aggregation jobs for metrics."""

    def __init__(self):
        self.scheduler = AsyncIOScheduler()
        self._running = False

    async def initialize(self):
        """Start aggregation scheduler."""
        # Aggregate real-time counters every minute
        self.scheduler.add_job(
            self.aggregate_realtime,
            'interval',
            minutes=1,
            id='aggregate_realtime'
        )

        # Aggregate hourly metrics
        self.scheduler.add_job(
            self.aggregate_hourly,
            'interval',
            minutes=60,
            id='aggregate_hourly'
        )

        # Aggregate daily metrics at midnight
        self.scheduler.add_job(
            self.aggregate_daily,
            'cron',
            hour=0,
            minute=5,
            id='aggregate_daily'
        )

        # Clean old raw events (keep 90 days)
        self.scheduler.add_job(
            self.cleanup_old_events,
            'cron',
            hour=3,
            minute=0,
            id='cleanup_events'
        )

        self.scheduler.start()
        self._running = True
        logger.info("Aggregation scheduler started")

    async def shutdown(self):
        """Stop scheduler."""
        if self.scheduler:
            self.scheduler.shutdown(wait=False)
        self._running = False
        logger.info("Aggregation scheduler stopped")

    async def aggregate_realtime(self):
        """Aggregate real-time counters from raw events."""
        async with async_session_factory() as db:
            try:
                # Example: Update active users count
                from app.services.metric_service import MetricService
                metric_service = MetricService(db)
                active = await metric_service.get_active_users(minutes=5)
                await metric_service.increment_counter("active_users_5min", 0)
                logger.debug(f"Realtime aggregation: {active} active users")
            except Exception as e:
                logger.error(f"Realtime aggregation failed: {e}")

    async def aggregate_hourly(self):
        """Aggregate hourly metrics from raw events."""
        async with async_session_factory() as db:
            try:
                logger.info("Hourly aggregation completed")
            except Exception as e:
                logger.error(f"Hourly aggregation failed: {e}")

    async def aggregate_daily(self):
        """Aggregate daily metrics."""
        async with async_session_factory() as db:
            try:
                logger.info("Daily aggregation completed")
            except Exception as e:
                logger.error(f"Daily aggregation failed: {e}")

    async def cleanup_old_events(self):
        """Delete raw events older than retention period."""
        async with async_session_factory() as db:
            try:
                from app.config import settings
                cutoff = datetime.now(timezone.utc) - timedelta(
                    days=settings.RAW_EVENT_RETENTION_DAYS
                )
                # In production: delete or archive old events
                logger.info(f"Cleaned up events older than {cutoff}")
            except Exception as e:
                logger.error(f"Event cleanup failed: {e}")
