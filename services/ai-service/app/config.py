"""AI Service Configuration"""

from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    APP_NAME: str = "Dripple AI Service"
    APP_VERSION: str = "2.0.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"

    DATABASE_URL: str = "postgresql+asyncpg://dripple:dripple_secret@postgres:5432/dripple"
    REDIS_URL: str = "redis://:dripple_redis@redis:6379/0"
    ELASTICSEARCH_URL: str = "http://elasticsearch:9200"

    # Moderation
    NSFW_THRESHOLD: float = 0.85
    VIOLENCE_THRESHOLD: float = 0.90
    HATE_SPEECH_THRESHOLD: float = 0.80
    SPAM_THRESHOLD: float = 0.75

    # Recommendations
    MAX_RECOMMENDATIONS: int = 50
    DIVERSITY_FACTOR: float = 0.3

    # Embeddings
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
    EMBEDDING_DIMENSION: int = 384

    CORS_ORIGINS: List[str] = ["*"]

    class Config:
        env_file = ".env"


settings = Settings()
