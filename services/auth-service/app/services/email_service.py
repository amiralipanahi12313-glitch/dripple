"""
Email Service (placeholder for production implementation)
"""

import logging
from app.config import settings

logger = logging.getLogger(__name__)


class EmailService:
    """Email sending service."""

    async def send_verification_email(self, email: str, token: str):
        """Send email verification link."""
        # In production: integrate with SendGrid, Mailgun, or SMTP
        logger.info(f"[EMAIL] Verification email sent to {email} with token {token}")

    async def send_password_reset(self, email: str, token: str):
        """Send password reset link."""
        logger.info(f"[EMAIL] Password reset sent to {email} with token {token}")

    async def send_welcome_email(self, email: str, username: str):
        """Send welcome email."""
        logger.info(f"[EMAIL] Welcome email sent to {email} for user {username}")
