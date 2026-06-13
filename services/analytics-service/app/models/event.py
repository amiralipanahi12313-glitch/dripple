"""Analytics Event Model"""

from sqlalchemy import (
    Column, Integer, String, DateTime, ForeignKey, Text, Float, BigInteger
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from app.database import Base


class AnalyticsEvent(Base):
    """Raw analytics event - every user action is recorded here."""
    __tablename__ = "analytics_events"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=True, index=True)
    event_type = Column(String(50), nullable=False, index=True)
    event_category = Column(String(50), nullable=False, index=True)
    event_data = Column(JSONB, default={})
    session_id = Column(String(100), nullable=True, index=True)
    device_type = Column(String(20), nullable=True)  # mobile, desktop, tablet
    platform = Column(String(20), nullable=True)  # ios, android, web
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(Text, nullable=True)
    duration_ms = Column(Integer, nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True
    )

    def __repr__(self):
        return f"<AnalyticsEvent(type='{self.event_type}', user={self.user_id})>"
