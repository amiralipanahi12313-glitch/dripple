"""
WebSocket Server - Main orchestrator
"""

from fastapi import WebSocket, WebSocketDisconnect
from app.connection_manager import ConnectionManager
from app.event_handler import EventHandler
from app.redis_pubsub import RedisPubSub
import logging
import time

logger = logging.getLogger(__name__)


class WebSocketServer:
    """Main WebSocket server managing connections and event routing."""

    def __init__(self, redis_pubsub: RedisPubSub):
        self.redis_pubsub = redis_pubsub
        self.connection_manager = ConnectionManager()
        self.event_handler = EventHandler(self.connection_manager, self.redis_pubsub)
        self.start_time = time.time()

    async def initialize(self):
        """Initialize server components."""
        await self.redis_pubsub.subscribe_to_events(self._handle_redis_event)
        logger.info("WebSocket server initialized")

    async def handle_connection(self, websocket: WebSocket, user_id: int):
        """
        Handle a new WebSocket connection lifecycle.
        - Authenticate
        - Register connection
        - Process events until disconnect
        - Cleanup on disconnect
        """
        # Register connection
        await self.connection_manager.register(user_id, websocket)
        logger.info(f"User {user_id} connected (total: {self.connection_manager.active_count})")

        try:
            # Start ping-pong keepalive
            await self._keepalive_loop(websocket, user_id)

        except WebSocketDisconnect:
            logger.info(f"User {user_id} disconnected normally")
        except Exception as e:
            logger.error(f"Error for user {user_id}: {e}")
        finally:
            # Cleanup connection
            await self.connection_manager.unregister(user_id, websocket)
            await self.event_handler.handle_disconnect(user_id)
            logger.info(f"User {user_id} fully disconnected (total: {self.connection_manager.active_count})")

    async def _keepalive_loop(self, websocket: WebSocket, user_id: int):
        """Main event loop with ping/pong keepalive."""
        from app.config import settings
        import asyncio

        last_pong = time.time()

        while True:
            try:
                # Receive message with timeout
                data = await asyncio.wait_for(
                    websocket.receive_json(),
                    timeout=settings.PING_INTERVAL_SECONDS
                )

                # Process event
                await self.event_handler.process_event(user_id, data)

            except asyncio.TimeoutError:
                # Send ping
                await websocket.send_json({"type": "ping", "timestamp": int(time.time())})

    async def _handle_redis_event(self, channel: str, data: dict):
        """Handle events received from Redis Pub/Sub (from other pods)."""
        event_type = data.get("type")
        target_user_id = data.get("user_id")

        if target_user_id and self.connection_manager.is_connected(target_user_id):
            await self.connection_manager.send_to_user(target_user_id, data)

    def get_uptime(self) -> float:
        """Get server uptime in seconds."""
        return time.time() - self.start_time

    async def shutdown(self):
        """Gracefully shutdown all connections."""
        await self.connection_manager.close_all()
        logger.info("All WebSocket connections closed")
