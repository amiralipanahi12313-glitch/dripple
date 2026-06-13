"""
Notification Handler - Real-time notification delivery
"""

from app.connection_manager import ConnectionManager
from app.redis_pubsub import RedisPubSub
import logging
import time

logger = logging.getLogger(__name__)


class NotificationHandler:
    """Delivers real-time notifications via WebSocket."""

    def __init__(self, connection_manager: ConnectionManager, redis_pubsub: RedisPubSub):
        self.connection_manager = connection_manager
        self.redis_pubsub = redis_pubsub

    async def send_notification(self, user_id: int, notification: dict):
        """Send a notification to a specific user."""
        payload = {
            "type": "notification",
            "notification": notification,
            "timestamp": int(time.time())
        }

        if self.connection_manager.is_connected(user_id):
            await self.connection_manager.send_to_user(user_id, payload)

        # Publish to Redis for other pods
        await self.redis_pubsub.publish_event({
            "type": "notification",
            "user_id": user_id,
            "data": payload
        })
