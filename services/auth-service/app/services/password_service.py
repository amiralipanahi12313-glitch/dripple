"""
Password Service
Handles hashing and verification using Argon2.
"""

from passlib.context import CryptContext
import re
from typing import Tuple

# Argon2 context
pwd_context = CryptContext(
    schemes=["argon2"],
    deprecated="auto",
    argon2__time_cost=3,
    argon2__memory_cost=65536,
    argon2__parallelism=4
)

# Common weak passwords blacklist
PASSWORD_BLACKLIST = {
    "password", "12345678", "qwerty123", "admin123", "letmein",
    "welcome", "monkey", "dragon", "master", "football",
    "iloveyou", "trustno1", "abc123", "123123", "sunshine"
}


class PasswordService:
    """Password hashing and validation service."""

    def hash_password(self, password: str) -> str:
        """Hash a password using Argon2."""
        return pwd_context.hash(password)

    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """Verify a password against its hash."""
        return pwd_context.verify(plain_password, hashed_password)

    @staticmethod
    def validate_strength(password: str) -> Tuple[bool, str]:
        """
        Validate password strength.
        Returns (is_valid, error_message).
        """
        if len(password) < 8:
            return False, "Password must be at least 8 characters"

        if len(password) > 128:
            return False, "Password must be less than 128 characters"

        if not re.search(r'[A-Z]', password):
            return False, "Password must contain an uppercase letter"

        if not re.search(r'[a-z]', password):
            return False, "Password must contain a lowercase letter"

        if not re.search(r'[0-9]', password):
            return False, "Password must contain a number"

        if not re.search(r'[!@#$%^&*(),.?\":{}|<>]', password):
            return False, "Password must contain a special character"

        if password.lower() in PASSWORD_BLACKLIST:
            return False, "This password is too common"

        return True, ""
