"""Aggregated Metric Models"""

from sqlalchemy import (
    Column, Integer, String, DateTime, Float, BigInteger
)
from sqlalchemy.dialects.postgresql import JSONB
from datetime import datetime, timezone
from app.database import Base


class HourlyMetric(Base):
    """Hourly aggregated metrics."""
    __tablename__ = "hourly_metrics"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    metric_name = Column(String(100), nullable=False, index=True)
    metric_value = Column(Float, nullable=False)
    dimension = Column(String(50), nullable=True)  # e.g., 'user', 'post', 'platform'
    dimension_value = Column(String(100), nullable=True)
    hour_bucket = Column(DateTime(timezone=True), nullable=False, index=True)
    extra_data = Column(JSONB, default={})
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class DailyMetric(Base):
    """Daily aggregated metrics."""
    __tablename__ = "daily_metrics"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    metric_name = Column(String(100), nullable=False, index=True)
    metric_value = Column(Float, nullable=False)
    dimension = Column(String(50), nullable=True)
    dimension_value = Column(String(100), nullable=True)
    day_bucket = Column(DateTime(timezone=True), nullable=False, index=True)
    extra_data = Column(JSONB, default={})
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class RealtimeCounter(Base):
    """Real-time counters (updated continuously)."""
    __tablename__ = "realtime_counters"

    id = Column(Integer, primary_key=True, autoincrement=True)
    counter_name = Column(String(100), unique=True, nullable=False, index=True)
    counter_value = Column(BigInteger, default=0)
    last_updated = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
