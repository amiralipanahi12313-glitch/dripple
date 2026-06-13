"""
Dripple AI Service - Main Entry Point
Handles content moderation, spam detection, recommendations, and semantic search.
Uses TensorFlow/PyTorch for ML models and pgvector for embeddings.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from app.config import settings
from app.database import engine, Base
from app.routers import moderation, recommendations, friends, search
import logging

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("ai-service")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan with model loading and cleanup."""
    logger.info("=" * 50)
    logger.info("Starting AI Service...")
    logger.info(f"Environment: {settings.ENVIRONMENT}")

    # Create database tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Preload ML models
    from app.services.moderation_service import ModerationService
    from app.services.spam_service import SpamService
    from app.services.embedding_service import EmbeddingService

    app.state.moderation_service = ModerationService()
    app.state.spam_service = SpamService()
    app.state.embedding_service = EmbeddingService()

    await app.state.moderation_service.initialize()
    await app.state.spam_service.initialize()
    await app.state.embedding_service.initialize()

    logger.info("AI Service started successfully")
    logger.info("=" * 50)

    yield

    # Cleanup
    await app.state.moderation_service.cleanup()
    await engine.dispose()
    logger.info("AI Service shut down")


app = FastAPI(
    title="Dripple AI Service",
    description="AI-powered content moderation, recommendations, and semantic search",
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

# Include routers
app.include_router(moderation.router, prefix="/moderation", tags=["Content Moderation"])
app.include_router(recommendations.router, prefix="/recommendations", tags=["Recommendations"])
app.include_router(friends.router, prefix="/friends", tags=["Friend Suggestions"])
app.include_router(search.router, prefix="/search", tags=["Semantic Search"])


@app.get("/health", tags=["Health"])
async def health():
    return {
        "status": "healthy",
        "service": "ai-service",
        "version": "2.0.0",
        "models_loaded": {
            "moderation": app.state.moderation_service.is_ready if hasattr(app.state, 'moderation_service') else False,
            "spam": app.state.spam_service.is_ready if hasattr(app.state, 'spam_service') else False,
            "embeddings": app.state.embedding_service.is_ready if hasattr(app.state, 'embedding_service') else False
        }
    }


@app.get("/", tags=["Root"])
async def root():
    return {"service": "Dripple AI Service", "version": "2.0.0", "docs": "/docs"}
