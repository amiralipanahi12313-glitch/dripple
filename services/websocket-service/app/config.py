"""
WebSocket Service Configuration
"""

from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    """Application settings."""

    APP_NAME: str = "Dripple WebSocket Service"
    APP_VERSION: str = "2.0.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"

    REDIS_URL: str = "redis://:dripple_redis@redis:6379/0"
    REDIS_CHANNEL_PREFIX: str = "dripple:ws:"

    JWT_SECRET: str = "dripple-jwt-secret"
    JWT_ALGORITHM: str = "HS256"

    MAX_CONNECTIONS_PER_USER: int = 5
    CONNECTION_TIMEOUT_SECONDS: int = 300
    PING_INTERVAL_SECONDS: int = 30
    PONG_TIMEOUT_SECONDS: int = 10

    CORS_ORIGINS: List[str] = ["*"]

    class Config:
        env_file = ".env"


settings = Settings()
