"""Recommendations Router"""

from fastapi import APIRouter, Request, Query
from typing import Optional, List

router = APIRouter()


@router.post("/feed")
async def get_feed_recommendations(
    request: Request,
    user_id: int = Query(...),
    limit: int = Query(20, ge=1, le=100)
):
    """Get personalized feed recommendations."""
    rec_service = request.app.state.recommendation_service
    return {"user_id": user_id, "recommendations": [], "total": 0}


@router.get("/trending/topics")
async def get_trending_topics(
    request: Request,
    hours: int = Query(24, ge=1, le=168),
    limit: int = Query(10, ge=1, le=50)
):
    """Get trending hashtags and topics."""
    rec_service = request.app.state.recommendation_service
    topics = await rec_service.get_trending_topics(hours, limit)
    return {"topics": topics, "hours": hours}


@router.get("/trending/posts")
async def get_trending_posts(
    request: Request,
    hours: int = Query(24, ge=1, le=168),
    limit: int = Query(20, ge=1, le=50)
):
    """Get trending posts."""
    rec_service = request.app.state.recommendation_service
    posts = await rec_service.get_trending_posts(hours, limit)
    return {"posts": posts, "hours": hours}
