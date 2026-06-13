"""
Admin Routes
"""

from fastapi import APIRouter

router = APIRouter()


@router.get("/users")
async def list_users():
    """List all users (admin only)."""
    return {"users": [], "total": 0}


@router.post("/users/{user_id}/suspend")
async def suspend_user(user_id: int):
    """Suspend a user."""
    return {"status": "suspended", "user_id": user_id}


@router.post("/users/{user_id}/unsuspend")
async def unsuspend_user(user_id: int):
    """Unsuspend a user."""
    return {"status": "unsuspended", "user_id": user_id}
