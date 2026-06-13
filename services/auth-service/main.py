"""
Dripple Auth Service - Main Entry Point
Handles authentication, authorization, OTP, and 2FA.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from app.config import settings
from app.database import engine, Base
from app.routers import auth, oauth, admin
from app.middleware.rate_limit import RateLimitMiddleware
from app.middleware.security import SecurityHeadersMiddleware
import logging

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan handler.
    Creates database tables on startup and cleans up on shutdown.
    """
    logger.info("Starting Auth Service...")

    # Create tables if not exists
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    logger.info("Auth Service started successfully")
    yield

    # Cleanup
    await engine.dispose()
    logger.info("Auth Service shut down")


# Create FastAPI application
app = FastAPI(
    title="Dripple Auth Service",
    description="Authentication & Authorization Microservice",
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["X-Require-2FA", "X-RateLimit-Remaining"],
)

# Custom Middleware
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RateLimitMiddleware)

# Include Routers
app.include_router(auth.router, prefix="/auth", tags=["Authentication"])
app.include_router(oauth.router, prefix="/oauth", tags=["OAuth"])
app.include_router(admin.router, prefix="/admin", tags=["Admin"])


@app.get("/health", tags=["Health"])
async def health_check():
    """
    Health check endpoint for Kubernetes liveness and readiness probes.
    """
    return {
        "status": "healthy",
        "service": "auth-service",
        "version": "2.0.0",
        "database": "connected"
    }


@app.get("/", tags=["Root"])
async def root():
    """Root endpoint returning service info."""
    return {
        "service": "Dripple Auth Service",
        "version": "2.0.0",
        "docs": "/docs"
    }
