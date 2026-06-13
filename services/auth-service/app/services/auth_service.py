"""
Core Authentication Service
Handles registration, login, token management, and 2FA.
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from datetime import datetime, timezone, timedelta
from typing import Tuple, Optional
import logging

from app.models.user import User
from app.models.token import RefreshToken, BlacklistedToken
from app.models.otp import OTPCode
from app.services.jwt_service import JWTService
from app.services.password_service import PasswordService
from app.services.otp_service import OTPService
from app.utils.exceptions import (
    UserAlreadyExistsError,
    InvalidCredentialsError,
    AccountSuspendedError,
    TokenRevokedError,
    OTPRequiredError,
    OTPInvalidError
)

logger = logging.getLogger(__name__)


class AuthService:
    """Authentication business logic."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.jwt_service = JWTService()
        self.password_service = PasswordService()
        self.otp_service = OTPService()

    async def register_user(self, username: str, email: str, password: str) -> Tuple[User, dict]:
        """
        Register a new user.
        Returns the user object and tokens.
        """
        # Check for existing user
        existing = await self.db.execute(
            select(User).where((User.username == username) | (User.email == email))
        )
        if existing.scalar_one_or_none():
            raise UserAlreadyExistsError("Username or email already exists")

        # Create user
        user = User(
            username=username.lower(),
            email=email.lower(),
            password_hash=self.password_service.hash_password(password)
        )
        self.db.add(user)
        await self.db.flush()
        await self.db.refresh(user)

        # Generate tokens
        tokens = await self._generate_tokens(user)

        logger.info(f"New user registered: {username}")
        return user, tokens

    async def login(self, username: str, password: str, otp_code: Optional[str] = None) -> dict:
        """
        Authenticate user and return tokens.
        Supports 2FA if enabled.
        """
        # Find user
        result = await self.db.execute(
            select(User).where(User.username == username.lower())
        )
        user = result.scalar_one_or_none()

        if not user:
            raise InvalidCredentialsError("Invalid username or password")

        # Check password
        if not self.password_service.verify_password(password, user.password_hash):
            raise InvalidCredentialsError("Invalid username or password")

        # Check suspension
        if user.is_suspended:
            raise AccountSuspendedError(user.suspend_reason or "Account suspended")

        # Check 2FA
        if user.totp_enabled:
            if not otp_code:
                raise OTPRequiredError("2FA code required")
            if not self.otp_service.verify_totp(user.totp_secret, otp_code):
                raise OTPInvalidError("Invalid 2FA code")

        # Update last login
        user.last_login = datetime.now(timezone.utc)
        await self.db.flush()

        # Generate tokens
        tokens = await self._generate_tokens(user)

        logger.info(f"User logged in: {username}")
        return tokens

    async def refresh_tokens(self, refresh_token_str: str) -> dict:
        """
        Refresh access and refresh tokens.
        Rotates the refresh token for security.
        """
        # Decode refresh token
        payload = self.jwt_service.decode_token(refresh_token_str)

        if payload.get("type") != "refresh":
            raise TokenRevokedError("Invalid token type")

        user_id = int(payload["sub"])

        # Check if token exists and not revoked
        result = await self.db.execute(
            select(RefreshToken).where(
                RefreshToken.token == refresh_token_str,
                RefreshToken.is_revoked == False
            )
        )
        token_record = result.scalar_one_or_none()

        if not token_record:
            raise TokenRevokedError("Token not found or revoked")

        # Revoke old refresh token
        token_record.is_revoked = True

        # Get user
        result = await self.db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()

        if not user:
            raise InvalidCredentialsError("User not found")

        # Generate new tokens
        tokens = await self._generate_tokens(user)

        logger.info(f"Tokens refreshed for user_id={user_id}")
        return tokens

    async def logout(self, user_id: int, refresh_token_str: Optional[str] = None, all_devices: bool = False):
        """Logout user by revoking tokens."""
        if all_devices:
            # Revoke all refresh tokens for user
            result = await self.db.execute(
                select(RefreshToken).where(
                    RefreshToken.user_id == user_id,
                    RefreshToken.is_revoked == False
                )
            )
            tokens = result.scalars().all()
            for token in tokens:
                token.is_revoked = True
            logger.info(f"All tokens revoked for user_id={user_id}")
        elif refresh_token_str:
            # Revoke specific token
            result = await self.db.execute(
                select(RefreshToken).where(RefreshToken.token == refresh_token_str)
            )
            token = result.scalar_one_or_none()
            if token:
                token.is_revoked = True
            logger.info(f"Token revoked for user_id={user_id}")

    async def _generate_tokens(self, user: User) -> dict:
        """Generate access and refresh token pair."""
        access_token = self.jwt_service.create_access_token(user.id, user.username)
        refresh_token = self.jwt_service.create_refresh_token(user.id)

        # Store refresh token
        token_record = RefreshToken(
            user_id=user.id,
            token=refresh_token,
            expires_at=datetime.now(timezone.utc) + timedelta(days=30)
        )
        self.db.add(token_record)
        await self.db.flush()

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "expires_in": 900,
            "user_id": user.id,
            "username": user.username
        }

    async def enable_2fa(self, user_id: int) -> dict:
        """Enable 2FA for user and return secret + QR code."""
        result = await self.db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if not user:
            raise InvalidCredentialsError("User not found")

        secret = self.otp_service.generate_secret()
        user.totp_secret = secret
        await self.db.flush()

        uri = self.otp_service.get_totp_uri(user.username, secret)
        qr_code = self.otp_service.generate_qr_code(uri)

        return {
            "secret": secret,
            "qr_code": qr_code,
            "uri": uri
        }

    async def verify_2fa(self, user_id: int, code: str) -> bool:
        """Verify 2FA code and enable if valid."""
        result = await self.db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if not user or not user.totp_secret:
            raise InvalidCredentialsError("2FA not configured")

        if self.otp_service.verify_totp(user.totp_secret, code):
            user.totp_enabled = True
            await self.db.flush()
            logger.info(f"2FA enabled for user_id={user_id}")
            return True

        return False

    async def disable_2fa(self, user_id: int, code: str) -> bool:
        """Disable 2FA with verification."""
        result = await self.db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if not user or not user.totp_secret:
            return False

        if self.otp_service.verify_totp(user.totp_secret, code):
            user.totp_secret = None
            user.totp_enabled = False
            await self.db.flush()
            logger.info(f"2FA disabled for user_id={user_id}")
            return True

        return False
