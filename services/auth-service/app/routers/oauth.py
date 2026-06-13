"""
OAuth Routes (Google, Apple)
"""

from fastapi import APIRouter

router = APIRouter()


@router.get("/google")
async def google_login():
    """Initiate Google OAuth flow."""
    return {
        "status": "redirect",
        "provider": "google",
        "url": "https://accounts.google.com/o/oauth2/v2/auth"
    }


@router.get("/google/callback")
async def google_callback(code: str, state: str = ""):
    """Handle Google OAuth callback."""
    # In production: exchange code for tokens, create/find user
    return {"status": "ok", "provider": "google", "code": code}


@router.get("/apple")
async def apple_login():
    """Initiate Apple OAuth flow."""
    return {
        "status": "redirect",
        "provider": "apple",
        "url": "https://appleid.apple.com/auth/authorize"
    }


@router.post("/apple/callback")
async def apple_callback(code: str, id_token: str = ""):
    """Handle Apple OAuth callback."""
    return {"status": "ok", "provider": "apple", "code": code}
