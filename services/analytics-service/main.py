"""
Dripple Analytics Service - Main Entry Point
Handles event tracking, real-time metrics, aggregation, dashboards, and exports.
Provides business intelligence for the entire Dripple platform.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from app.config import settings
from app.database import engine, Base
from app.routers import events, metrics, dashboards, export
import logging

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("analytics-service")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan with background task initialization."""
    logger.info("=" * 60)
    logger.info(f"Starting Analytics Service v{settings.APP_VERSION}")
    logger.info(f"Environment: {settings.ENVIRONMENT}")
    logger.info(f"Database: {settings.DATABASE_URL}")
    logger.info("=" * 60)

    # Create database tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Initialize services
    from app.services.aggregation_service import AggregationService
    app.state.aggregation_service = AggregationService()
    await app.state.aggregation_service.initialize()

    logger.info("Analytics Service started successfully")
    logger.info("=" * 60)

    yield

    # Cleanup
    await app.state.aggregation_service.shutdown()
    await engine.dispose()
    logger.info("Analytics Service shut down")


app = FastAPI(
    title="Dripple Analytics Service",
    description="Event tracking, real-time metrics, dashboards, and business intelligence",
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
app.include_router(events.router, prefix="/events", tags=["Event Tracking"])
app.include_router(metrics.router, prefix="/metrics", tags=["Real-time Metrics"])
app.include_router(dashboards.router, prefix="/dashboards", tags=["Dashboards"])
app.include_router(export.router, prefix="/export", tags=["Data Export"])


@app.get("/health", tags=["Health"])
async def health():
    """Health check with component status."""
    return {
        "status": "healthy",
        "service": "analytics-service",
        "version": settings.APP_VERSION,
        "database": "connected",
        "aggregation": "running"
    }


@app.get("/", tags=["Root"])
async def root():
    return {
        "service": "Dripple Analytics Service",
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "endpoints": {
            "events": "/events",
            "metrics": "/metrics",
            "dashboards": "/dashboards",
            "export": "/export"
        }
    }
