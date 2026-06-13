"""
Presence Handler - Online/Offline status events
"""

from app.connection_manager import ConnectionManager
import logging
import time

logger = logging.getLogger(__name__)


class PresenceHandler:
    """Handles presence (online/offline) events."""

    def __init__(self, connection_manager: ConnectionManager):
        self.connection_manager = connection_manager

    async def handle_check(self, user_id: int, data: dict):
        """Check online status of users."""
        target_user_ids = data.get("user_ids", [])
        if not target_user_ids:
            return

        statuses = {}
        for uid in target_user_ids:
            statuses[str(uid)] = self.connection_manager.is_online(uid)

        await self.connection_manager.send_to_user(user_id, {
            "type": "presence_status",
            "statuses": statuses,
            "timestamp": int(time.time())
        })

    async def handle_offline(self, user_id: int):
        """Notify that a user went offline."""
        # Broadcast to relevant users (followers, active chats)
        await self.connection_manager.broadcast({
            "type": "user_offline",
            "user_id": user_id,
            "timestamp": int(time.time())
        }, exclude_user_id=user_id)
