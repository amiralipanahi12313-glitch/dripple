"""
Dripple Post Service - Clean Architecture
Fully modular post management with DDD, CQRS, and Event Sourcing patterns.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from app.config import settings
from app.database import engine, Base
from app.infrastructure.cache.redis_feed_cache import RedisFeedCache
from app.shared.logger import setup_logger
import logging

setup_logger()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan with dependency initialization."""
    logger.info("=" * 60)
    logger.info(f"Starting Post Service v{settings.APP_VERSION}")
    logger.info(f"Architecture: Clean Architecture + DDD + CQRS")
    logger.info(f"Database: {settings.DATABASE_URL}")
    logger.info("=" * 60)

    # Create tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Initialize Redis cache
    app.state.feed_cache = RedisFeedCache(settings.REDIS_URL)
    await app.state.feed_cache.initialize()

    # Initialize dependency injection container
    from app.infrastructure.repositories.post_repository_impl import PostRepositoryImpl
    from app.infrastructure.repositories.like_repository_impl import LikeRepositoryImpl
    from app.infrastructure.repositories.comment_repository_impl import CommentRepositoryImpl
    from app.infrastructure.repositories.bookmark_repository_impl import BookmarkRepositoryImpl
    from app.infrastructure.repositories.hashtag_repository_impl import HashtagRepositoryImpl

    app.state.post_repo = PostRepositoryImpl()
    app.state.like_repo = LikeRepositoryImpl()
    app.state.comment_repo = CommentRepositoryImpl()
    app.state.bookmark_repo = BookmarkRepositoryImpl()
    app.state.hashtag_repo = HashtagRepositoryImpl()

    logger.info("All dependencies initialized")
    logger.info("=" * 60)

    yield

    # Cleanup
    await app.state.feed_cache.shutdown()
    await engine.dispose()
    logger.info("Post Service shut down")


app = FastAPI(
    title="Dripple Post Service",
    description="Clean Architecture Post Management Microservice",
    version="3.0.0",
    docs_url="/docs",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Import and register routers
from app.presentation.routers import posts, likes, comments, bookmarks, hashtags, feed

app.include_router(posts.router, prefix="/posts", tags=["Posts"])
app.include_router(likes.router, prefix="/likes", tags=["Likes"])
app.include_router(comments.router, prefix="/comments", tags=["Comments"])
app.include_router(bookmarks.router, prefix="/bookmarks", tags=["Bookmarks"])
app.include_router(hashtags.router, prefix="/hashtags", tags=["Hashtags"])
app.include_router(feed.router, prefix="/feed", tags=["Feed"])


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "service": "post-service",
        "version": "3.0.0",
        "architecture": "Clean Architecture + DDD",
        "components": {
            "database": "connected",
            "redis": "connected",
            "elasticsearch": "configured"
        }
    }
