"""
Unit tests for Auth Service business logic.
"""

import pytest
from unittest.mock import AsyncMock, patch
from app.services.auth_service import AuthService
from app.utils.exceptions import (
    UserAlreadyExistsError,
    InvalidCredentialsError,
    AccountSuspendedError
)


class TestAuthService:

    @pytest.fixture
    def mock_db(self):
        return AsyncMock()

    @pytest.fixture
    def auth_service(self, mock_db):
        return AuthService(mock_db)

    @pytest.mark.asyncio
    async def test_register_user_success(self, auth_service, mock_db):
        """Test successful user registration."""
        mock_db.execute.return_value.scalar_one_or_none.return_value = None

        user, tokens = await auth_service.register_user(
            username="newuser",
            email="new@example.com",
            password="StrongP@ss1!"
        )

        assert user.username == "newuser"
        assert user.email == "new@example.com"
        assert "access_token" in tokens
        assert "refresh_token" in tokens
        assert tokens["token_type"] == "bearer"

    @pytest.mark.asyncio
    async def test_register_duplicate_user(self, auth_service, mock_db):
        """Test duplicate user registration fails."""
        mock_user = AsyncMock()
        mock_db.execute.return_value.scalar_one_or_none.return_value = mock_user

        with pytest.raises(UserAlreadyExistsError):
            await auth_service.register_user(
                username="existing",
                email="existing@example.com",
                password="StrongP@ss1!"
            )

    @pytest.mark.asyncio
    async def test_login_success(self, auth_service, mock_db):
        """Test successful login."""
        mock_user = AsyncMock()
        mock_user.username = "testuser"
        mock_user.password_hash = "$argon2id$..."
        mock_user.is_suspended = False
        mock_user.totp_enabled = False
        mock_db.execute.return_value.scalar_one_or_none.return_value = mock_user

        with patch.object(auth_service.password_service, 'verify_password', return_value=True):
            tokens = await auth_service.login(
                username="testuser",
                password="StrongP@ss1!"
            )

        assert "access_token" in tokens
        assert tokens["username"] == "testuser"

    @pytest.mark.asyncio
    async def test_login_invalid_credentials(self, auth_service, mock_db):
        """Test login with wrong password."""
        mock_user = AsyncMock()
        mock_user.password_hash = "$argon2id$..."
        mock_db.execute.return_value.scalar_one_or_none.return_value = mock_user

        with patch.object(auth_service.password_service, 'verify_password', return_value=False):
            with pytest.raises(InvalidCredentialsError):
                await auth_service.login(
                    username="testuser",
                    password="WrongPassword"
                )

    @pytest.mark.asyncio
    async def test_login_suspended_account(self, auth_service, mock_db):
        """Test login with suspended account."""
        mock_user = AsyncMock()
        mock_user.is_suspended = True
        mock_user.suspend_reason = "Violation of terms"
        mock_db.execute.return_value.scalar_one_or_none.return_value = mock_user

        with patch.object(auth_service.password_service, 'verify_password', return_value=True):
            with pytest.raises(AccountSuspendedError):
                await auth_service.login(
                    username="testuser",
                    password="StrongP@ss1!"
                )
