"""Event Service - Core event tracking and processing"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, text
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional, Any
import logging
import hashlib
import json

logger = logging.getLogger(__name__)


class EventService:
    """Tracks and queries analytics events."""

    # Valid event types
    VALID_EVENT_TYPES = {
        # User events
        "user_registered", "user_login", "user_logout",
        "profile_view", "profile_edit", "user_follow", "user_unfollow",
        # Content events
        "post_created", "post_viewed", "post_liked", "post_unliked",
        "post_shared", "post_bookmarked", "post_reported",
        "story_created", "story_viewed", "reel_viewed",
        # Engagement events
        "comment_created", "comment_liked",
        "message_sent", "message_read",
        # Search events
        "search_performed", "search_clicked",
        # Session events
        "session_start", "session_end", "app_opened", "app_closed",
        # Revenue events
        "wallet_topup", "wallet_spend", "subscription_started",
    }

    EVENT_CATEGORIES = {
        "user_registered": "user", "user_login": "user", "user_logout": "user",
        "profile_view": "user", "profile_edit": "user",
        "user_follow": "social", "user_unfollow": "social",
        "post_created": "content", "post_viewed": "content",
        "post_liked": "engagement", "post_unliked": "engagement",
        "post_shared": "engagement", "post_bookmarked": "engagement",
        "post_reported": "moderation",
        "story_created": "content", "story_viewed": "content",
        "reel_viewed": "content",
        "comment_created": "engagement", "comment_liked": "engagement",
        "message_sent": "communication", "message_read": "communication",
        "search_performed": "discovery", "search_clicked": "discovery",
        "session_start": "session", "session_end": "session",
        "app_opened": "session", "app_closed": "session",
        "wallet_topup": "revenue", "wallet_spend": "revenue",
        "subscription_started": "revenue",
    }

    def __init__(self, db: AsyncSession):
        self.db = db

    async def track(self, event_type: str, user_id: Optional[int] = None, **kwargs) -> Dict[str, Any]:
        """
        Track a new analytics event.
        Validates event type and stores with metadata.
        """
        if event_type not in self.VALID_EVENT_TYPES:
            raise ValueError(f"Invalid event type: {event_type}")

        from app.models.event import AnalyticsEvent

        event = AnalyticsEvent(
            user_id=user_id,
            event_type=event_type,
            event_category=self.EVENT_CATEGORIES.get(event_type, "other"),
            event_data=kwargs.get("event_data", {}),
            session_id=kwargs.get("session_id"),
            device_type=kwargs.get("device_type"),
            platform=kwargs.get("platform"),
            ip_address=kwargs.get("ip_address"),
            user_agent=kwargs.get("user_agent"),
            duration_ms=kwargs.get("duration_ms"),
            created_at=kwargs.get("timestamp", datetime.now(timezone.utc))
        )

        self.db.add(event)
        await self.db.flush()

        logger.debug(f"Tracked event: {event_type} (user={user_id})")

        return {
            "event_id": event.id,
            "event_type": event_type,
            "user_id": user_id,
            "timestamp": event.created_at.isoformat()
        }

    async def track_batch(self, events: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Track multiple events in batch for performance."""
        results = []
        for evt in events:
            result = await self.track(**evt)
            results.append(result)
        return results

    async def get_event_count(
        self,
        event_type: Optional[str] = None,
        user_id: Optional[int] = None,
        since: Optional[datetime] = None,
        until: Optional[datetime] = None
    ) -> int:
        """Get count of events with optional filters."""
        from app.models.event import AnalyticsEvent

        conditions = []
        if event_type:
            conditions.append(AnalyticsEvent.event_type == event_type)
        if user_id:
            conditions.append(AnalyticsEvent.user_id == user_id)
        if since:
            conditions.append(AnalyticsEvent.created_at >= since)
        if until:
            conditions.append(AnalyticsEvent.created_at <= until)

        query = select(func.count()).where(and_(*conditions)) if conditions else select(func.count())
        result = await self.db.execute(query)
        return result.scalar() or 0

    async def get_events_by_type(
        self,
        event_type: str,
        since: Optional[datetime] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Get recent events of a specific type."""
        from app.models.event import AnalyticsEvent

        conditions = [AnalyticsEvent.event_type == event_type]
        if since:
            conditions.append(AnalyticsEvent.created_at >= since)

        result = await self.db.execute(
            select(AnalyticsEvent)
            .where(and_(*conditions))
            .order_by(AnalyticsEvent.created_at.desc())
            .limit(limit)
        )
        events = result.scalars().all()

        return [self._serialize_event(e) for e in events]

    def _serialize_event(self, event) -> Dict[str, Any]:
        return {
            "id": event.id,
            "user_id": event.user_id,
            "event_type": event.event_type,
            "event_category": event.event_category,
            "event_data": event.event_data,
            "session_id": event.session_id,
            "device_type": event.device_type,
            "platform": event.platform,
            "duration_ms": event.duration_ms,
            "timestamp": event.created_at.isoformat()
        }
