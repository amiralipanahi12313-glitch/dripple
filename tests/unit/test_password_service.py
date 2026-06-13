"""
Unit tests for Password Service.
"""

import pytest
from app.services.password_service import PasswordService


class TestPasswordService:

    @pytest.fixture
    def password_service(self):
        return PasswordService()

    def test_hash_password(self, password_service):
        """Test password hashing produces different output."""
        password = "StrongP@ss1!"
        hashed = password_service.hash_password(password)
        assert hashed != password
        assert hashed.startswith("$argon2")

    def test_verify_correct_password(self, password_service):
        """Test verifying correct password."""
        password = "StrongP@ss1!"
        hashed = password_service.hash_password(password)
        assert password_service.verify_password(password, hashed) is True

    def test_verify_wrong_password(self, password_service):
        """Test verifying incorrect password."""
        password = "StrongP@ss1!"
        hashed = password_service.hash_password(password)
        assert password_service.verify_password("WrongPassword", hashed) is False

    def test_validate_strong_password(self, password_service):
        """Test strong password validation."""
        valid, msg = password_service.validate_strength("StrongP@ss1!")
        assert valid is True
        assert msg == ""

    def test_validate_short_password(self, password_service):
        """Test short password validation."""
        valid, msg = password_service.validate_strength("Abc1!")
        assert valid is False
        assert "at least 8 characters" in msg

    def test_validate_no_uppercase(self, password_service):
        """Test password without uppercase."""
        valid, msg = password_service.validate_strength("weakpassword1!")
        assert valid is False
        assert "uppercase" in msg

    def test_validate_no_lowercase(self, password_service):
        """Test password without lowercase."""
        valid, msg = password_service.validate_strength("STRONGPASSWORD1!")
        assert valid is False
        assert "lowercase" in msg

    def test_validate_no_number(self, password_service):
        """Test password without number."""
        valid, msg = password_service.validate_strength("StrongPassword!")
        assert valid is False
        assert "number" in msg

    def test_validate_no_special(self, password_service):
        """Test password without special character."""
        valid, msg = password_service.validate_strength("StrongPass1")
        assert valid is False
        assert "special character" in msg

    def test_validate_blacklisted(self, password_service):
        """Test blacklisted password."""
        valid, msg = password_service.validate_strength("password123!")
        assert valid is False
        assert "too common" in msg
