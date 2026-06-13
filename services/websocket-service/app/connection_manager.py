"""
Connection Manager - Manages WebSocket connections with rooms support
"""

from fastapi import WebSocket
from typing import Dict, Set, Optional
import asyncio
import logging
import time

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manages all active WebSocket connections with user-to-connection mapping."""

    def __init__(self):
        # user_id -> set of WebSocket connections (multiple devices)
        self._connections: Dict[int, Set[WebSocket]] = {}

        # user_id -> timestamp of last activity
        self._last_seen: Dict[int, float] = {}

        # room_id -> set of user_ids
        self._rooms: Dict[str, Set[int]] = {}

        # Lock for thread safety
        self._lock = asyncio.Lock()

    @property
    def active_count(self) -> int:
        """Total number of active WebSocket connections."""
        return sum(len(conns) for conns in self._connections.values())

    @property
    def online_count(self) -> int:
        """Number of unique online users."""
        return len(self._connections)

    @property
    def rooms(self) -> Dict[str, Set[int]]:
        return self._rooms

    async def register(self, user_id: int, websocket: WebSocket):
        """Register a new WebSocket connection for a user."""
        async with self._lock:
            if user_id not in self._connections:
                self._connections[user_id] = set()
            self._connections[user_id].add(websocket)
            self._last_seen[user_id] = time.time()

        await websocket.accept()

    async def unregister(self, user_id: int, websocket: WebSocket):
        """Remove a WebSocket connection for a user."""
        async with self._lock:
            if user_id in self._connections:
                self._connections[user_id].discard(websocket)
                if not self._connections[user_id]:
                    del self._connections[user_id]

    def is_connected(self, user_id: int) -> bool:
        """Check if a user has active connections."""
        return user_id in self._connections and len(self._connections[user_id]) > 0

    def is_online(self, user_id: int) -> bool:
        """Check if user is online (has active connections)."""
        return self.is_connected(user_id)

    async def send_to_user(self, user_id: int, data: dict):
        """Send a message to all connections of a specific user."""
        if user_id in self._connections:
            dead_connections = set()
            for websocket in self._connections[user_id]:
                try:
                    await websocket.send_json(data)
                except Exception:
                    dead_connections.add(websocket)

            # Clean dead connections
            for dead in dead_connections:
                self._connections[user_id].discard(dead)

    async def broadcast(self, data: dict, exclude_user_id: Optional[int] = None):
        """Broadcast a message to all connected users."""
        for user_id in list(self._connections.keys()):
            if exclude_user_id and user_id == exclude_user_id:
                continue
            await self.send_to_user(user_id, data)

    async def broadcast_to_room(self, room_id: str, data: dict, exclude_user_id: Optional[int] = None):
        """Broadcast to all users in a specific room."""
        if room_id in self._rooms:
            for user_id in self._rooms[room_id]:
                if exclude_user_id and user_id == exclude_user_id:
                    continue
                await self.send_to_user(user_id, data)

    async def join_room(self, user_id: int, room_id: str):
        """Add a user to a room."""
        async with self._lock:
            if room_id not in self._rooms:
                self._rooms[room_id] = set()
            self._rooms[room_id].add(user_id)

    async def leave_room(self, user_id: int, room_id: str):
        """Remove a user from a room."""
        async with self._lock:
            if room_id in self._rooms:
                self._rooms[room_id].discard(user_id)
                if not self._rooms[room_id]:
                    del self._rooms[room_id]

    def get_online_users(self) -> list:
        """Get list of online user IDs."""
        return list(self._connections.keys())

    async def close_all(self):
        """Close all connections gracefully."""
        for user_id, connections in list(self._connections.items()):
            for websocket in connections:
                try:
                    await websocket.close(code=1001, reason="Server shutting down")
                except Exception:
                    pass
        self._connections.clear()
        self._rooms.clear()
