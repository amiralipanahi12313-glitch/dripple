"""
Dripple WebSocket Service - Main Entry Point
Handles all real-time communication with horizontal scaling via Redis Pub/Sub.

Architecture:
- FastAPI for HTTP endpoints (health, stats)
- WebSocket connections managed by ConnectionManager
- Redis Pub/Sub for cross-pod message broadcasting
- Event-driven handlers for message, typing, presence, notification
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from app.config import settings
from app.server import WebSocketServer
from app.redis_pubsub import RedisPubSub
import asyncio
import logging
import signal

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("websocket-service")

# Global instances
ws_server = None
redis_pubsub = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan:
    - Startup: Initialize WebSocket server and Redis Pub/Sub
    - Shutdown: Gracefully close all connections
    """
    global ws_server, redis_pubsub

    logger.info("=" * 50)
    logger.info("Starting WebSocket Service...")
    logger.info(f"Environment: {settings.ENVIRONMENT}")
    logger.info(f"Redis: {settings.REDIS_URL}")
    logger.info("=" * 50)

    # Initialize Redis Pub/Sub for cross-pod communication
    redis_pubsub = RedisPubSub(
        redis_url=settings.REDIS_URL,
        channel_prefix=settings.REDIS_CHANNEL_PREFIX
    )
    await redis_pubsub.connect()

    # Initialize WebSocket server
    ws_server = WebSocketServer(redis_pubsub=redis_pubsub)
    await ws_server.initialize()

    logger.info("WebSocket Service started successfully")

    # Graceful shutdown handling
    loop = asyncio.get_event_loop()

    def shutdown_handler():
        logger.info("Shutdown signal received")
        asyncio.create_task(shutdown())

    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            loop.add_signal_handler(sig, shutdown_handler)
        except NotImplementedError:
            pass

    yield

    await shutdown()


async def shutdown():
    """Gracefully shutdown all connections and services."""
    global ws_server, redis_pubsub
    logger.info("Shutting down WebSocket Service...")

    if ws_server:
        await ws_server.shutdown()

    if redis_pubsub:
        await redis_pubsub.disconnect()

    logger.info("WebSocket Service shut down")


app = FastAPI(
    title="Dripple WebSocket Service",
    description="Real-time communication service with horizontal scaling",
    version="2.0.0",
    docs_url="/docs",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["Health"])
async def health():
    """Health check with detailed status."""
    return {
        "status": "healthy",
        "service": "websocket-service",
        "version": "2.0.0",
        "redis": "connected" if redis_pubsub and redis_pubsub.is_connected else "disconnected",
        "active_connections": ws_server.connection_manager.active_count if ws_server else 0
    }


@app.get("/stats", tags=["Stats"])
async def stats():
    """Get WebSocket server statistics."""
    if not ws_server:
        return {"error": "Server not initialized"}

    return {
        "active_connections": ws_server.connection_manager.active_count,
        "online_users": ws_server.connection_manager.online_count,
        "rooms": len(ws_server.connection_manager.rooms),
        "uptime_seconds": ws_server.get_uptime() if ws_server else 0
    }


@app.get("/", tags=["Root"])
async def root():
    return {
        "service": "Dripple WebSocket Service",
        "version": "2.0.0",
        "docs": "/docs"
    }
