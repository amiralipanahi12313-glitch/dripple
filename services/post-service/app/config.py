"""Post Service Configuration"""
from pydantic_settings import BaseSettings
from typing import List, Optional

class Settings(BaseSettings):
    APP_NAME: str = "Dripple Post Service"
    APP_VERSION: str = "3.0.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"

    DATABASE_URL: str = "postgresql+asyncpg://dripple:dripple_secret@postgres:5432/dripple"
    DATABASE_POOL_SIZE: int = 30
    DATABASE_MAX_OVERFLOW: int = 15

    REDIS_URL: str = "redis://:dripple_redis@redis:6379/0"
    ELASTICSEARCH_URL: str = "http://elasticsearch:9200"

    FEED_CACHE_TTL_SECONDS: int = 300
    MAX_POSTS_PER_FEED: int = 100
    MAX_CAPTION_LENGTH: int = 2200
    MAX_MEDIA_PER_POST: int = 10
    MAX_HASHTAGS_PER_POST: int = 30

    JWT_SECRET: str = "dripple-jwt-secret"
    JWT_ALGORITHM: str = "HS256"

    CORS_ORIGINS: List[str] = ["*"]

    class Config:
        env_file = ".env"

settings = Settings()
