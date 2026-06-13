"""
User Model
"""

from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from app.database import Base


class User(Base):
    __tablename__ = "users"

    # Primary
    id = Column(Integer, primary_key=True, index=True)

    # Identity
    username = Column(String(80), unique=True, nullable=False, index=True)
    email = Column(String(120), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)

    # Profile
    bio = Column(Text, default="")
    profile_pic = Column(String(500), default="")
    theme_color = Column(String(20), default="#0095f6")

    # Verification
    is_verified = Column(Boolean, default=False)
    is_private = Column(Boolean, default=False)
    email_verified = Column(Boolean, default=False)
    verification_token = Column(String(100), nullable=True)
    verification_timestamp = Column(Integer, nullable=True)

    # Security
    is_suspended = Column(Boolean, default=False)
    suspend_reason = Column(String(200), default="")

    # 2FA
    totp_secret = Column(String(100), nullable=True)
    totp_enabled = Column(Boolean, default=False)
    backup_codes = Column(Text, default="[]")

    # Login tracking
    last_login = Column(DateTime, nullable=True)
    last_active = Column(DateTime, nullable=True)
    known_devices = Column(Text, default="[]")

    # Wallet
    wallet_balance = Column(Integer, default=0)

    # Timestamps
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    refresh_tokens = relationship("RefreshToken", back_populates="user", cascade="all, delete-orphan")
    otp_codes = relationship("OTPCode", back_populates="user", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<User(id={self.id}, username='{self.username}')>"
