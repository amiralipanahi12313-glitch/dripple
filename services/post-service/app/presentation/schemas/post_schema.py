"""Post Schemas for API"""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


class CreatePostRequest(BaseModel):
    user_id: int
    caption: str = Field(default="", max_length=2200)
    media_urls: List[str] = Field(default_factory=list, max_length=10)
    post_type: str = Field(default="regular", pattern="^(regular|story|reel|audio)$")
    location_name: Optional[str] = None
    location_lat: Optional[float] = None
    location_lng: Optional[float] = None


class PostResponse(BaseModel):
    id: int
    user_id: int
    caption: str = ""
    post_type: str = "regular"
    media_count: int = 0
    likes_count: int = 0
    comments_count: int = 0
    view_count: int = 0
    hashtags: List[str] = []
    created_at: str = ""
    updated_at: Optional[str] = None

    class Config:
        from_attributes = True


class PostListResponse(BaseModel):
    posts: List[PostResponse]
    total: int
    page: int
    limit: int
    has_more: bool
