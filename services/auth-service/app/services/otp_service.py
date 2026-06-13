"""
OTP and 2FA Service
"""

import pyotp
import qrcode
from io import BytesIO
import base64
from typing import Tuple
from app.config import settings


class OTPService:
    """TOTP-based OTP and 2FA service."""

    def generate_secret(self) -> str:
        """Generate a new TOTP secret."""
        return pyotp.random_base32()

    def get_totp_uri(self, username: str, secret: str) -> str:
        """Generate TOTP provisioning URI."""
        return pyotp.totp.TOTP(secret).provisioning_uri(
            name=username,
            issuer_name=settings.OTP_ISSUER
        )

    def generate_qr_code(self, uri: str) -> str:
        """Generate QR code as base64 string."""
        img = qrcode.make(uri, box_size=10, border=2)
        buffer = BytesIO()
        img.save(buffer, format="PNG")
        return base64.b64encode(buffer.getvalue()).decode("utf-8")

    def verify_totp(self, secret: str, code: str) -> bool:
        """Verify a TOTP code."""
        if not secret or not code:
            return False
        totp = pyotp.TOTP(secret)
        return totp.verify(code, valid_window=settings.OTP_VALID_WINDOW)

    def generate_email_otp(self) -> Tuple[str, str]:
        """Generate a 6-digit OTP for email verification."""
        import random
        code = ''.join([str(random.randint(0, 9)) for _ in range(6)])
        return code, code
