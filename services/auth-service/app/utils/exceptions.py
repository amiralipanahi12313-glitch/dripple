"""
Custom Exceptions
"""


class AuthServiceError(Exception):
    """Base exception for Auth Service."""
    pass


class UserAlreadyExistsError(AuthServiceError):
    """User already exists."""
    pass


class InvalidCredentialsError(AuthServiceError):
    """Invalid username or password."""
    pass


class AccountSuspendedError(AuthServiceError):
    """Account is suspended."""
    pass


class TokenRevokedError(AuthServiceError):
    """Token has been revoked."""
    pass


class OTPRequiredError(AuthServiceError):
    """OTP/2FA code required."""
    pass


class OTPInvalidError(AuthServiceError):
    """OTP/2FA code is invalid."""
    pass
