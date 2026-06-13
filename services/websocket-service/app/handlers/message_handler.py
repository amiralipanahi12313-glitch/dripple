"""
Message Handler - Chat message events
"""

from app.connection_manager import ConnectionManager
from app.redis_pubsub import RedisPubSub
import logging
import time

logger = logging.getLogger(__name__)


class MessageHandler:
    """Handles chat message events."""

    def __init__(self, connection_manager: ConnectionManager, redis_pubsub: RedisPubSub):
        self.connection_manager = connection_manager
        self.redis_pubsub = redis_pubsub

    async def handle(self, sender_id: int, data: dict):
        """Handle an incoming chat message."""
        receiver_id = data.get("receiver_id")
        text = data.get("text", "")
        message_id = data.get("message_id", f"msg_{int(time.time())}")

        if not receiver_id:
            return

        # Build message payload
        payload = {
            "type": "new_message",
            "message_id": message_id,
            "sender_id": sender_id,
            "text": text,
            "timestamp": int(time.time())
        }

        # Send to receiver if online on this pod
        if self.connection_manager.is_connected(receiver_id):
            await self.connection_manager.send_to_user(receiver_id, payload)

        # Also publish to Redis for other pods
        await self.redis_pubsub.publish_event({
            "type": "new_message",
            "user_id": receiver_id,
            "data": payload
        })

        # Send confirmation to sender
        await self.connection_manager.send_to_user(sender_id, {
            "type": "message_sent",
            "message_id": message_id,
            "status": "delivered"
        })

    async def handle_read_receipt(self, reader_id: int, data: dict):
        """Handle read receipt."""
        message_id = data.get("message_id")
        sender_id = data.get("sender_id")

        if sender_id and self.connection_manager.is_connected(sender_id):
            await self.connection_manager.send_to_user(sender_id, {
                "type": "message_read",
                "message_id": message_id,
                "read_by": reader_id,
                "timestamp": int(time.time())
            })

    async def handle_delete(self, user_id: int, data: dict):
        """Handle message deletion for everyone."""
        message_id = data.get("message_id")

        await self.redis_pubsub.publish_event({
            "type": "message_deleted",
            "data": {
                "message_id": message_id,
                "deleted_by": user_id,
                "timestamp": int(time.time())
            }
        })
