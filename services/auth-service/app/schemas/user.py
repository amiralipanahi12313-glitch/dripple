"""
User Schemas
"""

from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from datetime import datetime


class UserResponse(BaseModel):
    """Public user response schema."""
    id: int
    username: str
    email: str
    bio: str = ""
    profile_pic: str = ""
    is_verified: bool = False
    created_at: datetime

    class Config:
        from_attributes = True


class UserUpdateRequest(BaseModel):
    """Schema for updating user profile."""
    bio: Optional[str] = Field(None, max_length=200)
    email: Optional[EmailStr] = None
    is_private: Optional[bool] = None
