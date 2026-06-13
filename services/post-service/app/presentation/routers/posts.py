"""
Post REST API Router
"""
from fastapi import APIRouter, Depends, Request, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, List
from app.database import get_db
from app.presentation.schemas.post_schema import (
    CreatePostRequest, PostResponse, PostListResponse
)
from app.application.use_cases.create_post import CreatePostUseCase, CreatePostRequest as UCRequest
from app.shared.exceptions import PostNotFoundError, UnauthorizedError

router = APIRouter()


@router.post("/", response_model=PostResponse, status_code=201)
async def create_post(
    request: Request,
    data: CreatePostRequest,
    db: AsyncSession = Depends(get_db)
):
    """Create a new post."""
    # In production: extract user_id from JWT
    user_id = data.user_id

    use_case = CreatePostUseCase(
        post_repository=request.app.state.post_repo,
        hashtag_repository=request.app.state.hashtag_repo
    )

    uc_request = UCRequest(
        user_id=user_id,
        caption_text=data.caption,
        media_urls=data.media_urls,
        post_type=data.post_type,
        location_name=data.location_name or "",
        location_lat=data.location_lat,
        location_lng=data.location_lng
    )

    result = await use_case.execute(uc_request)
    return PostResponse(
        id=result.post_id,
        user_id=result.user_id,
        caption=result.caption,
        post_type=result.post_type,
        created_at=result.created_at,
        hashtags=result.hashtags
    )


@router.get("/{post_id}", response_model=PostResponse)
async def get_post(
    request: Request,
    post_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Get a post by ID."""
    post = await request.app.state.post_repo.find_by_id(post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    return PostResponse(
        id=post.id,
        user_id=post.user_id,
        caption=str(post.caption),
        post_type=post.post_type.value,
        likes_count=post.likes_count,
        comments_count=post.comments_count,
        created_at=post.created_at.isoformat()
    )


@router.delete("/{post_id}", status_code=200)
async def delete_post(
    request: Request,
    post_id: int,
    user_id: int = Query(...),
    db: AsyncSession = Depends(get_db)
):
    """Soft delete a post."""
    deleted = await request.app.state.post_repo.soft_delete(post_id, user_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Post not found or unauthorized")
    return {"status": "deleted", "post_id": post_id}
