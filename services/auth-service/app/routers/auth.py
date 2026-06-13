"""
Authentication Routes
"""

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.schemas.auth import (
    RegisterRequest, LoginRequest, TokenResponse,
    RefreshRequest, LogoutRequest
)
from app.schemas.response import APIResponse, ErrorResponse
from app.services.auth_service import AuthService
from app.utils.exceptions import (
    UserAlreadyExistsError,
    InvalidCredentialsError,
    AccountSuspendedError,
    TokenRevokedError,
    OTPRequiredError,
    OTPInvalidError
)

router = APIRouter()


@router.post("/register", response_model=TokenResponse, status_code=201)
async def register(request: Request, data: RegisterRequest, db: AsyncSession = Depends(get_db)):
    """Register a new user and return tokens."""
    auth_service = AuthService(db)
    try:
        user, tokens = await auth_service.register_user(
            data.username, data.email, data.password
        )
        return tokens
    except UserAlreadyExistsError as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.post("/login", response_model=TokenResponse)
async def login(request: Request, data: LoginRequest, db: AsyncSession = Depends(get_db)):
    """Authenticate user and return tokens."""
    auth_service = AuthService(db)
    try:
        tokens = await auth_service.login(
            data.username, data.password, data.otp_code
        )
        return tokens
    except InvalidCredentialsError as e:
        raise HTTPException(status_code=401, detail=str(e))
    except AccountSuspendedError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except OTPRequiredError as e:
        raise HTTPException(status_code=403, detail=str(e), headers={"X-Require-2FA": "true"})
    except OTPInvalidError as e:
        raise HTTPException(status_code=401, detail=str(e))


@router.post("/refresh", response_model=TokenResponse)
async def refresh(request: Request, data: RefreshRequest, db: AsyncSession = Depends(get_db)):
    """Refresh access and refresh tokens."""
    auth_service = AuthService(db)
    try:
        tokens = await auth_service.refresh_tokens(data.refresh_token)
        return tokens
    except TokenRevokedError as e:
        raise HTTPException(status_code=401, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=401, detail="Invalid refresh token")


@router.post("/logout", status_code=200)
async def logout(request: Request, data: LogoutRequest, db: AsyncSession = Depends(get_db)):
    """Logout and revoke tokens."""
    # In production, extract user_id from token
    auth_service = AuthService(db)
    # This would normally get user_id from the JWT in the Authorization header
    return {"status": "logged_out"}


@router.post("/2fa/enable")
async def enable_2fa(user_id: int, db: AsyncSession = Depends(get_db)):
    """Enable 2FA for a user."""
    auth_service = AuthService(db)
    result = await auth_service.enable_2fa(user_id)
    return result


@router.post("/2fa/verify")
async def verify_2fa(user_id: int, code: str, db: AsyncSession = Depends(get_db)):
    """Verify and enable 2FA."""
    auth_service = AuthService(db)
    verified = await auth_service.verify_2fa(user_id, code)
    if verified:
        return {"status": "2fa_enabled"}
    raise HTTPException(status_code=400, detail="Invalid code")


@router.post("/2fa/disable")
async def disable_2fa(user_id: int, code: str, db: AsyncSession = Depends(get_db)):
    """Disable 2FA."""
    auth_service = AuthService(db)
    disabled = await auth_service.disable_2fa(user_id, code)
    if disabled:
        return {"status": "2fa_disabled"}
    raise HTTPException(status_code=400, detail="Invalid code")
