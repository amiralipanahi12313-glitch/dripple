"""
Event Handler - Routes incoming WebSocket events to appropriate handlers
"""

from app.connection_manager import ConnectionManager
from app.redis_pubsub import RedisPubSub
from app.handlers.message_handler import MessageHandler
from app.handlers.typing_handler import TypingHandler
from app.handlers.presence_handler import PresenceHandler
from app.handlers.notification_handler import NotificationHandler
import logging

logger = logging.getLogger(__name__)


class EventHandler:
    """Main event router for WebSocket messages."""

    def __init__(self, connection_manager: ConnectionManager, redis_pubsub: RedisPubSub):
        self.connection_manager = connection_manager
        self.redis_pubsub = redis_pubsub

        # Initialize handlers
        self.message_handler = MessageHandler(connection_manager, redis_pubsub)
        self.typing_handler = TypingHandler(connection_manager)
        self.presence_handler = PresenceHandler(connection_manager)
        self.notification_handler = NotificationHandler(connection_manager, redis_pubsub)

        # Event routing map
        self._event_map = {
            "message": self.message_handler.handle,
            "message_read": self.message_handler.handle_read_receipt,
            "message_delete": self.message_handler.handle_delete,
            "typing_start": self.typing_handler.handle_start,
            "typing_stop": self.typing_handler.handle_stop,
            "presence_check": self.presence_handler.handle_check,
            "subscribe": self._handle_subscribe,
            "unsubscribe": self._handle_unsubscribe,
            "ping": self._handle_ping,
        }

    async def process_event(self, user_id: int, data: dict):
        """
        Process an incoming WebSocket event.
        Routes to the appropriate handler based on event type.
        """
        event_type = data.get("type", "")

        if not event_type:
            logger.warning(f"Received event without type from user {user_id}")
            return

        handler = self._event_map.get(event_type)

        if handler:
            try:
                await handler(user_id, data)
            except Exception as e:
                logger.error(f"Error handling event '{event_type}' from user {user_id}: {e}")
                await self.connection_manager.send_to_user(user_id, {
                    "type": "error",
                    "message": "Failed to process event",
                    "original_type": event_type
                })
        else:
            logger.warning(f"Unknown event type '{event_type}' from user {user_id}")

    async def handle_disconnect(self, user_id: int):
        """Handle user disconnection."""
        await self.presence_handler.handle_offline(user_id)
        # Notify followers that user went offline
        await self.redis_pubsub.publish_event({
            "type": "user_offline",
            "user_id": user_id,
            "timestamp": __import__('time').time()
        })

    async def _handle_subscribe(self, user_id: int, data: dict):
        """Subscribe to a room/channel."""
        room = data.get("room", "")
        if room:
            await self.connection_manager.join_room(user_id, room)
            await self.connection_manager.send_to_user(user_id, {
                "type": "subscribed",
                "room": room
            })

    async def _handle_unsubscribe(self, user_id: int, data: dict):
        """Unsubscribe from a room/channel."""
        room = data.get("room", "")
        if room:
            await self.connection_manager.leave_room(user_id, room)

    async def _handle_ping(self, user_id: int, data: dict):
        """Respond to ping with pong."""
        await self.connection_manager.send_to_user(user_id, {
            "type": "pong",
            "timestamp": __import__('time').time()
        })
