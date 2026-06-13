"""
JWT Token Service
Handles creation, verification, and decoding of JWT tokens.
"""

from jose import jwt, JWTError, ExpiredSignatureError
from datetime import datetime, timezone, timedelta
from typing import Dict, Optional
from app.config import settings
import logging

logger = logging.getLogger(__name__)


class JWTService:
    """JWT Token management service."""

    def __init__(self):
        self.secret = settings.JWT_SECRET
        self.algorithm = settings.JWT_ALGORITHM
        self.access_expire = settings.ACCESS_TOKEN_EXPIRE_MINUTES
        self.refresh_expire = settings.REFRESH_TOKEN_EXPIRE_DAYS

    def create_access_token(self, user_id: int, username: str) -> str:
        """Create a new access token."""
        expire = datetime.now(timezone.utc) + timedelta(minutes=self.access_expire)
        payload = {
            "sub": str(user_id),
            "username": username,
            "type": "access",
            "exp": expire,
            "iat": datetime.now(timezone.utc)
        }
        return jwt.encode(payload, self.secret, algorithm=self.algorithm)

    def create_refresh_token(self, user_id: int) -> str:
        """Create a new refresh token."""
        expire = datetime.now(timezone.utc) + timedelta(days=self.refresh_expire)
        payload = {
            "sub": str(user_id),
            "type": "refresh",
            "exp": expire,
            "iat": datetime.now(timezone.utc)
        }
        return jwt.encode(payload, self.secret, algorithm=self.algorithm)

    def decode_token(self, token: str) -> Dict:
        """Decode and verify a JWT token. Raises on invalid/expired tokens."""
        try:
            payload = jwt.decode(token, self.secret, algorithms=[self.algorithm])
            return payload
        except ExpiredSignatureError:
            logger.warning("Token has expired")
            raise
        except JWTError as e:
            logger.warning(f"Invalid token: {e}")
            raise

    def is_token_valid(self, token: str) -> bool:
        """Check if token is valid and not expired."""
        try:
            self.decode_token(token)
            return True
        except (ExpiredSignatureError, JWTError):
            return False
