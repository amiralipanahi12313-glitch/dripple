"""
Redis Pub/Sub - Cross-pod message broadcasting
"""

import redis.asyncio as redis
import json
import logging
from typing import Callable, Optional

logger = logging.getLogger(__name__)


class RedisPubSub:
    """Redis Pub/Sub for cross-pod WebSocket message broadcasting."""

    def __init__(self, redis_url: str, channel_prefix: str = "dripple:ws:"):
        self.redis_url = redis_url
        self.channel_prefix = channel_prefix
        self.client: Optional[redis.Redis] = None
        self.pubsub: Optional[redis.client.PubSub] = None
        self._is_connected = False

    @property
    def is_connected(self) -> bool:
        return self._is_connected

    async def connect(self):
        """Connect to Redis."""
        self.client = redis.from_url(self.redis_url, decode_responses=True)
        self.pubsub = self.client.pubsub()
        self._is_connected = True
        logger.info("Connected to Redis")

    async def disconnect(self):
        """Disconnect from Redis."""
        if self.pubsub:
            await self.pubsub.unsubscribe()
            await self.pubsub.close()
        if self.client:
            await self.client.aclose()
        self._is_connected = False
        logger.info("Disconnected from Redis")

    async def publish_event(self, data: dict):
        """Publish an event to all pods."""
        if not self.client:
            return

        channel = f"{self.channel_prefix}events"
        message = json.dumps(data)
        await self.client.publish(channel, message)

    async def subscribe_to_events(self, callback: Callable):
        """Subscribe to events from other pods."""
        if not self.pubsub:
            return

        channel = f"{self.channel_prefix}events"
        await self.pubsub.subscribe(channel)

        async for message in self.pubsub.listen():
            if message["type"] == "message":
                try:
                    data = json.loads(message["data"])
                    await callback(channel, data)
                except json.JSONDecodeError:
                    logger.error(f"Invalid JSON in Redis message: {message['data']}")
