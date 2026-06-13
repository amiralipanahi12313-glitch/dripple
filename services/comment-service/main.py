from fastapi import FastAPI, HTTPException, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy import (
    Column, Integer, String, Text, Boolean, DateTime, ForeignKey,
    select, desc, func, and_
)
from datetime import datetime, timezone
from typing import Optional, List
import os

app = FastAPI(title="Comment Service", version="1.0.0")

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://dripple:dripple_secret@postgres:5432/dripple"
)

engine = create_async_engine(DATABASE_URL, echo=False)
async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
Base = declarative_base()

# ========================
# Models
# ========================
class Comment(Base):
    __tablename__ = "comments"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=False, index=True)
    post_id = Column(Integer, nullable=False, index=True)
    text = Column(Text, nullable=False)
    parent_id = Column(Integer, ForeignKey("comments.id"), nullable=True, index=True)
    is_edited = Column(Boolean, default=False)
    is_deleted = Column(Boolean, default=False)
    is_pinned = Column(Boolean, default=False)
    likes_count = Column(Integer, default=0)
    replies_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    updated_at = Column(DateTime, nullable=True)

class CommentLike(Base):
    __tablename__ = "comment_likes"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, nullable=False, index=True)
    comment_id = Column(Integer, ForeignKey("comments.id"), nullable=False, index=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

class CommentReport(Base):
    __tablename__ = "comment_reports"

    id = Column(Integer, primary_key=True)
    reporter_id = Column(Integer, nullable=False)
    comment_id = Column(Integer, ForeignKey("comments.id"), nullable=False)
    reason = Column(String(200), nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

# ========================
# Schemas
# ========================
class CommentCreate(BaseModel):
    user_id: int
    text: str = Field(..., min_length=1, max_length=500)
    parent_id: Optional[int] = None

class CommentUpdate(BaseModel):
    text: str = Field(..., min_length=1, max_length=500)

class CommentResponse(BaseModel):
    id: int
    user_id: int
    post_id: int
    text: str
    parent_id: Optional[int]
    is_edited: bool
    is_pinned: bool
    likes_count: int
    replies_count: int
    created_at: str
    updated_at: Optional[str]
    is_liked: bool = False
    replies: Optional[List["CommentResponse"]] = None

class CommentLikeRequest(BaseModel):
    user_id: int

class CommentReportRequest(BaseModel):
    reporter_id: int
    reason: str = Field(..., min_length=1, max_length=200)

class PaginatedComments(BaseModel):
    comments: List[CommentResponse]
    total: int
    page: int
    limit: int
    has_more: bool

# ========================
# Dependency
# ========================
async def get_db():
    async with async_session() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()

# ========================
# Helper Functions
# ========================
async def get_likes_count(db: AsyncSession, comment_id: int) -> int:
    result = await db.execute(
        select(func.count()).where(CommentLike.comment_id == comment_id)
    )
    return result.scalar() or 0

async def get_replies_count(db: AsyncSession, comment_id: int) -> int:
    result = await db.execute(
        select(func.count()).where(
            and_(Comment.parent_id == comment_id, Comment.is_deleted == False)
        )
    )
    return result.scalar() or 0

async def is_liked_by(db: AsyncSession, comment_id: int, user_id: int) -> bool:
    result = await db.execute(
        select(CommentLike).where(
            and_(CommentLike.comment_id == comment_id, CommentLike.user_id == user_id)
        )
    )
    return result.scalar_one_or_none() is not None

async def get_comment_with_likes(db: AsyncSession, comment_id: int, user_id: Optional[int]) -> Optional[CommentResponse]:
    result = await db.execute(select(Comment).where(Comment.id == comment_id))
    comment = result.scalar_one_or_none()
    if not comment:
        return None
    return CommentResponse(
        id=comment.id,
        user_id=comment.user_id,
        post_id=comment.post_id,
        text=comment.text,
        parent_id=comment.parent_id,
        is_edited=comment.is_edited,
        is_pinned=comment.is_pinned,
        likes_count=comment.likes_count,
        replies_count=comment.replies_count,
        created_at=comment.created_at.isoformat(),
        updated_at=comment.updated_at.isoformat() if comment.updated_at else None,
        is_liked=await is_liked_by(db, comment_id, user_id) if user_id else False
    )

async def build_comment_tree(db: AsyncSession, parent_comment: Comment, user_id: Optional[int], max_depth: int = 3, current_depth: int = 0) -> CommentResponse:
    """Build comment thread with nested replies"""
    comment_resp = CommentResponse(
        id=parent_comment.id,
        user_id=parent_comment.user_id,
        post_id=parent_comment.post_id,
        text=parent_comment.text,
        parent_id=parent_comment.parent_id,
        is_edited=parent_comment.is_edited,
        is_pinned=parent_comment.is_pinned,
        likes_count=parent_comment.likes_count,
        replies_count=parent_comment.replies_count,
        created_at=parent_comment.created_at.isoformat(),
        updated_at=parent_comment.updated_at.isoformat() if parent_comment.updated_at else None,
        is_liked=await is_liked_by(db, parent_comment.id, user_id) if user_id else False
    )
    
    if current_depth < max_depth:
        # Get child comments
        result = await db.execute(
            select(Comment)
            .where(
                and_(
                    Comment.parent_id == parent_comment.id,
                    Comment.is_deleted == False
                )
            )
            .order_by(Comment.created_at.asc())
            .limit(5)  # Max 5 nested replies shown inline
        )
        children = result.scalars().all()
        
        if children:
            comment_resp.replies = []
            for child in children:
                child_resp = await build_comment_tree(db, child, user_id, max_depth, current_depth + 1)
                comment_resp.replies.append(child_resp)
    
    return comment_resp

# ========================
# Routes
# ========================

@app.post("/comments", response_model=CommentResponse)
async def create_comment(comment_data: CommentCreate, db: AsyncSession = Depends(get_db)):
    """Create a new comment or reply"""
    # If parent_id provided, verify parent exists and update parent's reply count
    if comment_data.parent_id:
        parent_result = await db.execute(
            select(Comment).where(Comment.id == comment_data.parent_id)
        )
        parent = parent_result.scalar_one_or_none()
        if not parent:
            raise HTTPException(status_code=404, detail="Parent comment not found")
        parent.replies_count += 1
    
    comment = Comment(
        user_id=comment_data.user_id,
        post_id=0,  # Will be set by parent if replying
        text=comment_data.text,
        parent_id=comment_data.parent_id
    )
    
    if comment_data.parent_id:
        comment.post_id = parent.post_id
    
    db.add(comment)
    await db.flush()
    await db.refresh(comment)
    
    return CommentResponse(
        id=comment.id,
        user_id=comment.user_id,
        post_id=comment.post_id,
        text=comment.text,
        parent_id=comment.parent_id,
        is_edited=False,
        is_pinned=False,
        likes_count=0,
        replies_count=0,
        created_at=comment.created_at.isoformat(),
        updated_at=None,
        is_liked=False
    )

@app.get("/posts/{post_id}/comments", response_model=PaginatedComments)
async def get_post_comments(
    post_id: int,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    sort: str = Query("latest", regex="^(latest|oldest|popular)$"),
    user_id: Optional[int] = Query(None),
    db: AsyncSession = Depends(get_db)
):
    """Get comments for a post with pagination and sorting"""
    offset = (page - 1) * limit
    
    # Base query
    base_query = select(Comment).where(
        and_(
            Comment.post_id == post_id,
            Comment.parent_id == None,  # Top-level comments only
            Comment.is_deleted == False
        )
    )
    
    # Sort
    if sort == "latest":
        base_query = base_query.order_by(desc(Comment.created_at))
    elif sort == "oldest":
        base_query = base_query.order_by(Comment.created_at.asc())
    elif sort == "popular":
        base_query = base_query.order_by(desc(Comment.likes_count))
    
    # Get total count
    count_query = select(func.count()).where(
        and_(
            Comment.post_id == post_id,
            Comment.parent_id == None,
            Comment.is_deleted == False
        )
    )
    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0
    
    # Get comments
    result = await db.execute(base_query.limit(limit).offset(offset))
    comments = result.scalars().all()
    
    # Build response with reply trees
    comment_responses = []
    for comment in comments:
        resp = await build_comment_tree(db, comment, user_id)
        comment_responses.append(resp)
    
    return PaginatedComments(
        comments=comment_responses,
        total=total,
        page=page,
        limit=limit,
        has_more=(offset + limit) < total
    )

@app.get("/comments/{comment_id}", response_model=CommentResponse)
async def get_comment(
    comment_id: int,
    user_id: Optional[int] = Query(None),
    db: AsyncSession = Depends(get_db)
):
    """Get a single comment with replies"""
    result = await db.execute(select(Comment).where(Comment.id == comment_id))
    comment = result.scalar_one_or_none()
    
    if not comment or comment.is_deleted:
        raise HTTPException(status_code=404, detail="Comment not found")
    
    return await build_comment_tree(db, comment, user_id, max_depth=3)

@app.put("/comments/{comment_id}")
async def update_comment(
    comment_id: int,
    comment_data: CommentUpdate,
    user_id: int = Query(...),
    db: AsyncSession = Depends(get_db)
):
    """Edit a comment (owner only)"""
    result = await db.execute(select(Comment).where(Comment.id == comment_id))
    comment = result.scalar_one_or_none()
    
    if not comment:
        raise HTTPException(status_code=404, detail="Comment not found")
    if comment.user_id != user_id:
        raise HTTPException(status_code=403, detail="Not your comment")
    if comment.is_deleted:
        raise HTTPException(status_code=400, detail="Comment is deleted")
    
    comment.text = comment_data.text
    comment.is_edited = True
    comment.updated_at = datetime.now(timezone.utc)
    await db.flush()
    
    return {"status": "updated", "comment_id": comment_id}

@app.delete("/comments/{comment_id}")
async def delete_comment(
    comment_id: int,
    user_id: int = Query(...),
    db: AsyncSession = Depends(get_db)
):
    """Soft delete a comment (owner only)"""
    result = await db.execute(select(Comment).where(Comment.id == comment_id))
    comment = result.scalar_one_or_none()
    
    if not comment:
        raise HTTPException(status_code=404, detail="Comment not found")
    if comment.user_id != user_id:
        raise HTTPException(status_code=403, detail="Not your comment")
    
    comment.is_deleted = True
    comment.text = "[deleted]"
    await db.flush()
    
    return {"status": "deleted"}

@app.post("/comments/{comment_id}/like")
async def like_comment(
    comment_id: int,
    like_data: CommentLikeRequest,
    db: AsyncSession = Depends(get_db)
):
    """Toggle like on a comment"""
    result = await db.execute(select(Comment).where(Comment.id == comment_id))
    comment = result.scalar_one_or_none()
    if not comment:
        raise HTTPException(status_code=404, detail="Comment not found")
    
    # Check existing like
    existing = await db.execute(
        select(CommentLike).where(
            and_(
                CommentLike.comment_id == comment_id,
                CommentLike.user_id == like_data.user_id
            )
        )
    )
    existing_like = existing.scalar_one_or_none()
    
    if existing_like:
        await db.delete(existing_like)
        comment.likes_count = max(0, comment.likes_count - 1)
        await db.flush()
        return {"status": "unliked", "likes_count": comment.likes_count}
    else:
        db.add(CommentLike(user_id=like_data.user_id, comment_id=comment_id))
        comment.likes_count += 1
        await db.flush()
        return {"status": "liked", "likes_count": comment.likes_count}

@app.post("/comments/{comment_id}/pin")
async def pin_comment(
    comment_id: int,
    user_id: int = Query(...),
    db: AsyncSession = Depends(get_db)
):
    """Pin/unpin a comment (post owner only)"""
    result = await db.execute(select(Comment).where(Comment.id == comment_id))
    comment = result.scalar_one_or_none()
    
    if not comment:
        raise HTTPException(status_code=404, detail="Comment not found")
    
    # In production, verify user owns the post
    comment.is_pinned = not comment.is_pinned
    await db.flush()
    
    return {"status": "pinned" if comment.is_pinned else "unpinned"}

@app.post("/comments/{comment_id}/report")
async def report_comment(
    comment_id: int,
    report_data: CommentReportRequest,
    db: AsyncSession = Depends(get_db)
):
    """Report a comment"""
    result = await db.execute(select(Comment).where(Comment.id == comment_id))
    comment = result.scalar_one_or_none()
    if not comment:
        raise HTTPException(status_code=404, detail="Comment not found")
    
    report = CommentReport(
        reporter_id=report_data.reporter_id,
        comment_id=comment_id,
        reason=report_data.reason
    )
    db.add(report)
    await db.flush()
    
    return {"status": "reported"}

@app.get("/users/{user_id}/comments")
async def get_user_comments(
    user_id: int,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=50),
    db: AsyncSession = Depends(get_db)
):
    """Get all comments by a user"""
    offset = (page - 1) * limit
    
    result = await db.execute(
        select(Comment)
        .where(
            and_(
                Comment.user_id == user_id,
                Comment.is_deleted == False
            )
        )
        .order_by(desc(Comment.created_at))
        .limit(limit)
        .offset(offset)
    )
    comments = result.scalars().all()
    
    return [
        CommentResponse(
            id=c.id,
            user_id=c.user_id,
            post_id=c.post_id,
            text=c.text,
            parent_id=c.parent_id,
            is_edited=c.is_edited,
            is_pinned=c.is_pinned,
            likes_count=c.likes_count,
            replies_count=c.replies_count,
            created_at=c.created_at.isoformat(),
            updated_at=c.updated_at.isoformat() if c.updated_at else None
        )
        for c in comments
    ]

@app.get("/comments/{comment_id}/likes")
async def get_comment_likes(
    comment_id: int,
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db)
):
    """Get users who liked a comment"""
    offset = (page - 1) * limit
    
    result = await db.execute(
        select(CommentLike.user_id, CommentLike.created_at)
        .where(CommentLike.comment_id == comment_id)
        .order_by(desc(CommentLike.created_at))
        .limit(limit)
        .offset(offset)
    )
    likes = result.all()
    
    return [
        {"user_id": user_id, "created_at": created_at.isoformat()}
        for user_id, created_at in likes
    ]

@app.get("/health")
async def health():
    return {"status": "healthy", "service": "comment-service"}
