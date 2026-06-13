"""Analytics Service Configuration"""

from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    APP_NAME: str = "Dripple Analytics Service"
    APP_VERSION: str = "2.0.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"

    DATABASE_URL: str = "postgresql+asyncpg://dripple:dripple_secret@postgres:5432/dripple"
    REDIS_URL: str = "redis://:dripple_redis@redis:6379/0"

    # Aggregation intervals (minutes)
    AGGREGATION_INTERVAL_REALTIME: int = 1
    AGGREGATION_INTERVAL_HOURLY: int = 60
    AGGREGATION_INTERVAL_DAILY: int = 1440

    # Retention
    RAW_EVENT_RETENTION_DAYS: int = 90
    AGGREGATED_METRIC_RETENTION_DAYS: int = 365

    # Export limits
    MAX_EXPORT_ROWS: int = 100000

    CORS_ORIGINS: List[str] = ["*"]

    class Config:
        env_file = ".env"


settings = Settings()
