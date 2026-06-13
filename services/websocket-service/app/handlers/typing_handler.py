"""
Typing Handler - Typing indicator events
"""

from app.connection_manager import ConnectionManager
import logging

logger = logging.getLogger(__name__)


class TypingHandler:
    """Handles typing indicator events."""

    def __init__(self, connection_manager: ConnectionManager):
        self.connection_manager = connection_manager

    async def handle_start(self, user_id: int, data: dict):
        """User started typing."""
        receiver_id = data.get("receiver_id")
        if receiver_id and self.connection_manager.is_connected(receiver_id):
            await self.connection_manager.send_to_user(receiver_id, {
                "type": "typing_start",
                "user_id": user_id,
                "timestamp": __import__('time').time()
            })

    async def handle_stop(self, user_id: int, data: dict):
        """User stopped typing."""
        receiver_id = data.get("receiver_id")
        if receiver_id and self.connection_manager.is_connected(receiver_id):
            await self.connection_manager.send_to_user(receiver_id, {
                "type": "typing_stop",
                "user_id": user_id
            })
