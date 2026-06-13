from fastapi import FastAPI, HTTPException, Depends, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy import (
    Column, Integer, String, DateTime, ForeignKey, UniqueConstraint,
    select, func, and_, or_, desc
)
from datetime import datetime, timezone
from typing import List, Optional
import os

app = FastAPI(title="Follow Service", version="1.0.0")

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
class Follow(Base):
    __tablename__ = "followers"
    __table_args__ = (UniqueConstraint("follower_id", "following_id", name="uq_follow"),)

    id = Column(Integer, primary_key=True)
    follower_id = Column(Integer, nullable=False, index=True)
    following_id = Column(Integer, nullable=False, index=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

class FollowRequest(Base):
    __tablename__ = "follow_requests"
    __table_args__ = (UniqueConstraint("follower_id", "following_id", name="uq_follow_request"),)

    id = Column(Integer, primary_key=True)
    follower_id = Column(Integer, nullable=False, index=True)
    following_id = Column(Integer, nullable=False, index=True)
    status = Column(String(20), default="pending")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, nullable=True)

class Block(Base):
    __tablename__ = "blocks"
    __table_args__ = (UniqueConstraint("blocker_id", "blocked_id", name="uq_block"),)

    id = Column(Integer, primary_key=True)
    blocker_id = Column(Integer, nullable=False, index=True)
    blocked_id = Column(Integer, nullable=False, index=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

# ========================
# Schemas
# ========================
class FollowAction(BaseModel):
    follower_id: int
    following_id: int

class FollowRequestAction(BaseModel):
    request_id: int
    action: str  # "accept" or "reject"

class BlockAction(BaseModel):
    blocker_id: int
    blocked_id: int

class UserRelation(BaseModel):
    user_id: int
    followers_count: int = 0
    following_count: int = 0
    posts_count: int = 0
    is_following: bool = False
    is_followed_by: bool = False
    is_blocked: bool = False
    has_requested: bool = False

class FollowerInfo(BaseModel):
    user_id: int
    username: str = ""
    profile_pic: str = ""
    is_following_back: bool = False
    followed_at: str

# ========================
# Dependency
# ========================
async def get_db():
    async with async_session() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()

# ========================
# Helper Functions
# ========================
async def get_followers_count(db: AsyncSession, user_id: int) -> int:
    result = await db.execute(
        select(func.count()).where(Follow.following_id == user_id)
    )
    return result.scalar() or 0

async def get_following_count(db: AsyncSession, user_id: int) -> int:
    result = await db.execute(
        select(func.count()).where(Follow.follower_id == user_id)
    )
    return result.scalar() or 0

async def is_following(db: AsyncSession, follower_id: int, following_id: int) -> bool:
    result = await db.execute(
        select(Follow).where(
            and_(
                Follow.follower_id == follower_id,
                Follow.following_id == following_id
            )
        )
    )
    return result.scalar_one_or_none() is not None

async def is_blocked(db: AsyncSession, user_id: int, target_id: int) -> bool:
    result = await db.execute(
        select(Block).where(
            and_(
                Block.blocker_id == user_id,
                Block.blocked_id == target_id
            )
        )
    )
    return result.scalar_one_or_none() is not None

async def has_pending_request(db: AsyncSession, follower_id: int, following_id: int) -> bool:
    result = await db.execute(
        select(FollowRequest).where(
            and_(
                FollowRequest.follower_id == follower_id,
                FollowRequest.following_id == following_id,
                FollowRequest.status == "pending"
            )
        )
    )
    return result.scalar_one_or_none() is not None

async def get_mutual_followers(db: AsyncSession, user_id_1: int, user_id_2: int) -> int:
    """Count mutual followers between two users"""
    result = await db.execute(
        select(func.count())
        .where(
            and_(
                Follow.following_id == user_id_1,
                Follow.follower_id.in_(
                    select(Follow.follower_id).where(Follow.following_id == user_id_2)
                )
            )
        )
    )
    return result.scalar() or 0

# ========================
# Routes
# ========================

@app.post("/follow")
async def follow_user(follow_data: FollowAction, db: AsyncSession = Depends(get_db)):
    """Follow a user (or request if private)"""
    if follow_data.follower_id == follow_data.following_id:
        raise HTTPException(status_code=400, detail="Cannot follow yourself")

    # Check if blocked
    if await is_blocked(db, follow_data.following_id, follow_data.follower_id):
        raise HTTPException(status_code=403, detail="You are blocked by this user")

    if await is_blocked(db, follow_data.follower_id, follow_data.following_id):
        raise HTTPException(status_code=403, detail="You have blocked this user")

    # Check if already following
    if await is_following(db, follow_data.follower_id, follow_data.following_id):
        raise HTTPException(status_code=400, detail="Already following")

    # In production, check if user is private and create follow request
    # For now, direct follow
    follow = Follow(
        follower_id=follow_data.follower_id,
        following_id=follow_data.following_id
    )
    db.add(follow)
    await db.flush()

    return {
        "status": "following",
        "follower_id": follow_data.follower_id,
        "following_id": follow_data.following_id,
        "created_at": follow.created_at.isoformat()
    }

@app.delete("/unfollow")
async def unfollow_user(
    follower_id: int = Query(...),
    following_id: int = Query(...),
    db: AsyncSession = Depends(get_db)
):
    """Unfollow a user"""
    result = await db.execute(
        select(Follow).where(
            and_(
                Follow.follower_id == follower_id,
                Follow.following_id == following_id
            )
        )
    )
    follow = result.scalar_one_or_none()
    if not follow:
        raise HTTPException(status_code=404, detail="Not following")

    await db.delete(follow)
    await db.flush()
    return {"status": "unfollowed"}

@app.get("/followers/{user_id}", response_model=List[FollowerInfo])
async def get_followers(
    user_id: int,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    current_user_id: Optional[int] = Query(None),
    db: AsyncSession = Depends(get_db)
):
    """Get followers of a user"""
    offset = (page - 1) * limit

    result = await db.execute(
        select(Follow)
        .where(Follow.following_id == user_id)
        .order_by(desc(Follow.created_at))
        .limit(limit)
        .offset(offset)
    )
    followers = result.scalars().all()

    response = []
    for follow in followers:
        is_following_back = False
        if current_user_id:
            is_following_back = await is_following(db, current_user_id, follow.follower_id)

        response.append(FollowerInfo(
            user_id=follow.follower_id,
            followed_at=follow.created_at.isoformat(),
            is_following_back=is_following_back
        ))

    return response

@app.get("/following/{user_id}", response_model=List[FollowerInfo])
async def get_following(
    user_id: int,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    current_user_id: Optional[int] = Query(None),
    db: AsyncSession = Depends(get_db)
):
    """Get users that a user follows"""
    offset = (page - 1) * limit

    result = await db.execute(
        select(Follow)
        .where(Follow.follower_id == user_id)
        .order_by(desc(Follow.created_at))
        .limit(limit)
        .offset(offset)
    )
    following = result.scalars().all()

    response = []
    for follow in following:
        is_following_back = False
        if current_user_id:
            is_following_back = await is_following(db, current_user_id, follow.following_id)

        response.append(FollowerInfo(
            user_id=follow.following_id,
            followed_at=follow.created_at.isoformat(),
            is_following_back=is_following_back
        ))

    return response

@app.get("/relation/{target_user_id}")
async def get_user_relation(
    target_user_id: int,
    current_user_id: int = Query(...),
    db: AsyncSession = Depends(get_db)
):
    """Get relationship status between two users"""
    followers_count = await get_followers_count(db, target_user_id)
    following_count = await get_following_count(db, target_user_id)

    relation = UserRelation(
        user_id=target_user_id,
        followers_count=followers_count,
        following_count=following_count,
        is_following=await is_following(db, current_user_id, target_user_id),
        is_followed_by=await is_following(db, target_user_id, current_user_id),
        is_blocked=await is_blocked(db, current_user_id, target_user_id),
        has_requested=await has_pending_request(db, current_user_id, target_user_id)
    )

    return relation

@app.get("/mutual/{user_id}")
async def get_mutual_followers_list(
    user_id: int,
    current_user_id: int = Query(...),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=50),
    db: AsyncSession = Depends(get_db)
):
    """Get mutual followers with another user"""
    offset = (page - 1) * limit

    # Find users that both follow
    result = await db.execute(
        select(Follow.follower_id)
        .where(
            and_(
                Follow.following_id == user_id,
                Follow.follower_id.in_(
                    select(Follow.follower_id).where(Follow.following_id == current_user_id)
                )
            )
        )
        .limit(limit)
        .offset(offset)
    )
    mutual_ids = result.scalars().all()

    return {
        "mutual_followers": [
            {"user_id": uid}
            for uid in mutual_ids
        ],
        "count": len(mutual_ids)
    }

@app.get("/suggestions/{user_id}")
async def get_follow_suggestions(
    user_id: int,
    limit: int = Query(10, ge=1, le=50),
    db: AsyncSession = Depends(get_db)
):
    """Get follow suggestions based on mutual followers"""
    # Find users followed by people you follow, but not by you
    result = await db.execute(
        select(Follow.following_id, func.count().label("mutual_count"))
        .where(
            and_(
                Follow.follower_id.in_(
                    select(Follow.following_id).where(Follow.follower_id == user_id)
                ),
                Follow.following_id != user_id,
                ~Follow.following_id.in_(
                    select(Follow.following_id).where(Follow.follower_id == user_id)
                )
            )
        )
        .group_by(Follow.following_id)
        .order_by(desc("mutual_count"))
        .limit(limit)
    )
    suggestions = result.all()

    return [
        {"user_id": uid, "mutual_followers": count}
        for uid, count in suggestions
    ]

@app.post("/block")
async def block_user(block_data: BlockAction, db: AsyncSession = Depends(get_db)):
    """Block a user"""
    if block_data.blocker_id == block_data.blocked_id:
        raise HTTPException(status_code=400, detail="Cannot block yourself")

    # Remove follow relationship if exists
    follow_result = await db.execute(
        select(Follow).where(
            or_(
                and_(
                    Follow.follower_id == block_data.blocker_id,
                    Follow.following_id == block_data.blocked_id
                ),
                and_(
                    Follow.follower_id == block_data.blocked_id,
                    Follow.following_id == block_data.blocker_id
                )
            )
        )
    )
    follows = follow_result.scalars().all()
    for follow in follows:
        await db.delete(follow)

    # Create block
    block = Block(blocker_id=block_data.blocker_id, blocked_id=block_data.blocked_id)
    db.add(block)
    await db.flush()

    return {"status": "blocked"}

@app.delete("/unblock")
async def unblock_user(
    blocker_id: int = Query(...),
    blocked_id: int = Query(...),
    db: AsyncSession = Depends(get_db)
):
    """Unblock a user"""
    result = await db.execute(
        select(Block).where(
            and_(
                Block.blocker_id == blocker_id,
                Block.blocked_id == blocked_id
            )
        )
    )
    block = result.scalar_one_or_none()
    if not block:
        raise HTTPException(status_code=404, detail="Block not found")

    await db.delete(block)
    await db.flush()
    return {"status": "unblocked"}

@app.get("/stats/{user_id}")
async def get_follow_stats(user_id: int, db: AsyncSession = Depends(get_db)):
    """Get follow statistics for a user"""
    followers = await get_followers_count(db, user_id)
    following = await get_following_count(db, user_id)

    # Get recent followers (last 7 days)
    week_ago = datetime.now(timezone.utc).replace(tzinfo=None)
    from datetime import timedelta
    week_ago = week_ago - timedelta(days=7)

    recent_result = await db.execute(
        select(func.count()).where(
            and_(
                Follow.following_id == user_id,
                Follow.created_at >= week_ago
            )
        )
    )
    recent_followers = recent_result.scalar() or 0

    return {
        "followers_count": followers,
        "following_count": following,
        "recent_followers_7d": recent_followers,
        "ratio": round(followers / max(following, 1), 2)
    }

@app.get("/health")
async def health():
    return {"status": "healthy", "service": "follow-service"}
