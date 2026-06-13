from fastapi import FastAPI, HTTPException, Depends, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy import (
    Column, Integer, String, Float, DateTime, ForeignKey, Text,
    select, func, desc, and_, or_, case
)
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Tuple
import numpy as np
import math
import os
import asyncio

app = FastAPI(title="AI Recommendation Engine", version="1.0.0")

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://dripple:dripple_secret@postgres:5432/dripple"
)
ELASTICSEARCH_URL = os.getenv("ELASTICSEARCH_URL", "http://elasticsearch:9200")

engine = create_async_engine(DATABASE_URL, echo=False)
async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
Base = declarative_base()

# ========================
# Models
# ========================
class UserInteraction(Base):
    __tablename__ = "user_interactions"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, nullable=False, index=True)
    post_id = Column(Integer, nullable=False, index=True)
    interaction_type = Column(String(20), nullable=False)
    weight = Column(Float, default=1.0)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)

class UserInterest(Base):
    __tablename__ = "user_interests"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, nullable=False, index=True)
    hashtag = Column(String(100), nullable=False, index=True)
    score = Column(Float, default=0.0)
    last_interaction = Column(DateTime, default=lambda: datetime.now(timezone.utc))

class PostEmbedding(Base):
    __tablename__ = "post_embeddings"

    id = Column(Integer, primary_key=True)
    post_id = Column(Integer, nullable=False, unique=True, index=True)
    hashtags_json = Column(Text, default="[]")
    engagement_score = Column(Float, default=0.0)
    trending_score = Column(Float, default=0.0)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

class UserEmbedding(Base):
    __tablename__ = "user_embeddings"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, nullable=False, unique=True, index=True)
    interests_json = Column(Text, default="{}")
    last_updated = Column(DateTime, default=lambda: datetime.now(timezone.utc))

class Recommendation(Base):
    __tablename__ = "recommendations"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, nullable=False, index=True)
    post_id = Column(Integer, nullable=False)
    score = Column(Float, default=0.0)
    recommendation_type = Column(String(20), default="feed")
    is_served = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)

# ========================
# Schemas
# ========================
class FeedRequest(BaseModel):
    user_id: int
    page: int = 1
    limit: int = 20

class PostScore(BaseModel):
    post_id: int
    score: float
    reason: str = ""

class FeedResponse(BaseModel):
    posts: List[PostScore]
    total: int
    page: int
    limit: int
    generation_time_ms: float

class TrendingRequest(BaseModel):
    hours: int = 24
    limit: int = 20
    user_id: Optional[int] = None

class UserSuggestion(BaseModel):
    user_id: int
    score: float
    mutual_followers: int = 0
    common_interests: List[str] = []

class SuggestionsResponse(BaseModel):
    users: List[UserSuggestion]
    total: int

class InterestResponse(BaseModel):
    hashtag: str
    score: float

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
# Scoring Algorithm
# ========================
class FeedScorer:
    """Core feed ranking algorithm"""

    # Engagement weights
    LIKE_WEIGHT = 0.3
    COMMENT_WEIGHT = 0.4
    SHARE_WEIGHT = 0.5
    BOOKMARK_WEIGHT = 0.4
    WATCH_TIME_WEIGHT = 0.7

    # Freshness decay factor
    DECAY_FACTOR = 0.8

    # Interaction type weights
    INTERACTION_WEIGHTS = {
        "like": 0.3,
        "comment": 0.5,
        "share": 0.7,
        "bookmark": 0.6,
        "view": 0.1,
        "profile_click": 0.2,
        "watch_time": 0.8
    }

    @staticmethod
    def calculate_engagement_score(
        likes: int,
        comments: int,
        shares: int,
        bookmarks: int,
        views: int
    ) -> float:
        """Calculate engagement score based on interaction counts"""
        return (
            likes * FeedScorer.LIKE_WEIGHT +
            comments * FeedScorer.COMMENT_WEIGHT +
            shares * FeedScorer.SHARE_WEIGHT +
            bookmarks * FeedScorer.BOOKMARK_WEIGHT +
            math.log1p(views) * FeedScorer.WATCH_TIME_WEIGHT
        )

    @staticmethod
    def calculate_time_decay(post_age_hours: float) -> float:
        """Apply time decay - newer content scores higher"""
        if post_age_hours <= 0:
            return 1.0
        return 1.0 / math.pow(1 + post_age_hours, FeedScorer.DECAY_FACTOR)

    @staticmethod
    def calculate_personalized_score(
        base_score: float,
        user_interest_match: float,
        creator_affinity: float,
        diversity_factor: float
    ) -> float:
        """Calculate final personalized score"""
        return (
            base_score * 0.3 +
            user_interest_match * 0.35 +
            creator_affinity * 0.2 +
            diversity_factor * 0.15
        )

# ========================
# Helper Functions
# ========================
async def get_user_interests(db: AsyncSession, user_id: int) -> Dict[str, float]:
    """Get user's topic interests with scores"""
    result = await db.execute(
        select(UserInterest)
        .where(UserInterest.user_id == user_id)
        .order_by(desc(UserInterest.score))
        .limit(50)
    )
    interests = result.scalars().all()
    return {i.hashtag: i.score for i in interests}

async def get_user_affinity(db: AsyncSession, user_id: int, creator_id: int) -> float:
    """Calculate affinity between user and creator"""
    result = await db.execute(
        select(func.count(), func.sum(UserInteraction.weight))
        .where(
            and_(
                UserInteraction.user_id == user_id,
                UserInteraction.post_id.in_(
                    select(UserInteraction.post_id).where(UserInteraction.user_id == creator_id)
                )
            )
        )
    )
    count, total_weight = result.one()
    if not count:
        return 0.0
    return total_weight / count if count > 0 else 0.0

async def get_post_engagement(db: AsyncSession, post_id: int) -> Tuple[int, int, int, int, int]:
    """Get engagement metrics for a post"""
    result = await db.execute(
        select(
            func.sum(case((UserInteraction.interaction_type == "like", 1), else_=0)),
            func.sum(case((UserInteraction.interaction_type == "comment", 1), else_=0)),
            func.sum(case((UserInteraction.interaction_type == "share", 1), else_=0)),
            func.sum(case((UserInteraction.interaction_type == "bookmark", 1), else_=0)),
            func.sum(case((UserInteraction.interaction_type == "view", 1), else_=0))
        )
        .where(UserInteraction.post_id == post_id)
    )
    row = result.one()
    return (
        row[0] or 0,
        row[1] or 0,
        row[2] or 0,
        row[3] or 0,
        row[4] or 0
    )

async def calculate_post_score(db: AsyncSession, post_id: int, post_age_hours: float) -> float:
    """Calculate composite score for a post"""
    likes, comments, shares, bookmarks, views = await get_post_engagement(db, post_id)
    engagement = FeedScorer.calculate_engagement_score(likes, comments, shares, bookmarks, views)
    decay = FeedScorer.calculate_time_decay(post_age_hours)
    return engagement * decay

async def update_user_interests(db: AsyncSession, user_id: int, hashtags: List[str], interaction_weight: float):
    """Update user interest scores based on interactions"""
    for hashtag in hashtags:
        result = await db.execute(
            select(UserInterest).where(
                and_(
                    UserInterest.user_id == user_id,
                    UserInterest.hashtag == hashtag
                )
            )
        )
        interest = result.scalar_one_or_none()

        if interest:
            interest.score += interaction_weight * 0.1
            interest.last_interaction = datetime.now(timezone.utc)
        else:
            db.add(UserInterest(
                user_id=user_id,
                hashtag=hashtag,
                score=interaction_weight,
                last_interaction=datetime.now(timezone.utc)
            ))

async def calculate_diversity_factor(seen_posts: List[int], candidate_hashtags: List[str], user_interests: Dict[str, float]) -> float:
    """Encourage content diversity"""
    if not seen_posts:
        return 0.5

    # Check how many candidate hashtags match user interests
    matches = sum(1 for h in candidate_hashtags if h in user_interests)
    total = len(candidate_hashtags) if candidate_hashtags else 1

    # If user has seen mostly their interests, boost diverse content
    interest_ratio = matches / total
    if interest_ratio < 0.3:
        return 0.8  # Boost diverse content
    return 0.5  # Balanced

# ========================
# Routes
# ========================
@app.post("/feed", response_model=FeedResponse)
async def generate_personalized_feed(
    request: FeedRequest,
    db: AsyncSession = Depends(get_db)
):
    """Generate personalized feed for a user"""
    start_time = datetime.now(timezone.utc)

    user_id = request.user_id
    page = request.page
    limit = request.limit
    offset = (page - 1) * limit

    # Get user interests
    user_interests = await get_user_interests(db, user_id)

    # Get candidate posts (not created by user, not already seen in recent recommendations)
    recent_recs_result = await db.execute(
        select(Recommendation.post_id)
        .where(
            and_(
                Recommendation.user_id == user_id,
                Recommendation.created_at >= datetime.now(timezone.utc) - timedelta(hours=24)
            )
        )
    )
    recent_post_ids = recent_recs_result.scalars().all()

    # Get posts for evaluation (simplified - in production, use batch processing)
    from sqlalchemy import text
    posts_query = text("""
        SELECT p.id, p.user_id, p.caption, p.created_at
        FROM posts p
        WHERE p.deleted = false
          AND p.is_story = false
          AND p.user_id != :user_id
        ORDER BY p.created_at DESC
        LIMIT 200
    """)
    result = await db.execute(posts_query, {"user_id": user_id})
    candidate_posts = result.fetchall()

    # Score each post
    scored_posts = []
    for row in candidate_posts:
        post_id = row[0]
        creator_id = row[1]
        caption = row[2] or ""
        created_at = row[3]

        # Calculate age in hours
        age_hours = (datetime.now(timezone.utc) - created_at).total_seconds() / 3600

        # Get engagement score
        engagement_score = await calculate_post_score(db, post_id, age_hours)

        # Extract hashtags from caption
        import re
        hashtags = re.findall(r'#(\w+)', caption.lower())

        # Calculate interest match
        interest_match = sum(user_interests.get(h, 0) for h in hashtags) / max(len(hashtags), 1)

        # Calculate creator affinity
        creator_affinity = await get_user_affinity(db, user_id, creator_id)

        # Calculate diversity factor
        diversity_factor = await calculate_diversity_factor(recent_post_ids, hashtags, user_interests)

        # Final score
        final_score = FeedScorer.calculate_personalized_score(
            engagement_score,
            interest_match,
            creator_affinity,
            diversity_factor
        )

        scored_posts.append(PostScore(
            post_id=post_id,
            score=round(final_score, 4),
            reason=f"engagement={engagement_score:.2f}, interest={interest_match:.2f}, affinity={creator_affinity:.2f}"
        ))

    # Sort by score
    scored_posts.sort(key=lambda x: x.score, reverse=True)

    # Paginate
    paginated_posts = scored_posts[offset:offset + limit]
    total = len(scored_posts)

    # Save recommendations for future analysis
    for post_score in paginated_posts:
        db.add(Recommendation(
            user_id=user_id,
            post_id=post_score.post_id,
            score=post_score.score,
            recommendation_type="feed"
        ))

    end_time = datetime.now(timezone.utc)
    generation_time = (end_time - start_time).total_seconds() * 1000

    return FeedResponse(
        posts=paginated_posts,
        total=total,
        page=page,
        limit=limit,
        generation_time_ms=round(generation_time, 2)
    )

@app.post("/trending", response_model=FeedResponse)
async def get_trending_posts(
    request: TrendingRequest,
    db: AsyncSession = Depends(get_db)
):
    """Get trending posts"""
    start_time = datetime.now(timezone.utc)

    # Get posts from the last N hours
    cutoff = datetime.now(timezone.utc) - timedelta(hours=request.hours)

    from sqlalchemy import text
    posts_query = text("""
        SELECT p.id, p.user_id, p.created_at
        FROM posts p
        WHERE p.deleted = false
          AND p.is_story = false
          AND p.created_at >= :cutoff
        ORDER BY p.created_at DESC
        LIMIT 100
    """)
    result = await db.execute(posts_query, {"cutoff": cutoff})
    candidate_posts = result.fetchall()

    scored_posts = []
    for row in candidate_posts:
        post_id = row[0]
        created_at = row[2]
        age_hours = (datetime.now(timezone.utc) - created_at).total_seconds() / 3600
        score = await calculate_post_score(db, post_id, age_hours)
        scored_posts.append(PostScore(post_id=post_id, score=round(score, 4)))

    scored_posts.sort(key=lambda x: x.score, reverse=True)
    top_posts = scored_posts[:request.limit]

    end_time = datetime.now(timezone.utc)
    generation_time = (end_time - start_time).total_seconds() * 1000

    return FeedResponse(
        posts=top_posts,
        total=len(scored_posts),
        page=1,
        limit=request.limit,
        generation_time_ms=round(generation_time, 2)
    )

@app.get("/interests/{user_id}", response_model=List[InterestResponse])
async def get_user_interests_route(user_id: int, db: AsyncSession = Depends(get_db)):
    """Get user's top interests"""
    interests = await get_user_interests(db, user_id)
    return [
        InterestResponse(hashtag=tag, score=score)
        for tag, score in sorted(interests.items(), key=lambda x: x[1], reverse=True)[:20]
    ]

@app.post("/interactions")
async def record_interaction(
    user_id: int = Query(...),
    post_id: int = Query(...),
    interaction_type: str = Query(..., regex="^(like|comment|share|bookmark|view|profile_click|watch_time)$"),
    weight: float = Query(1.0),
    db: AsyncSession = Depends(get_db)
):
    """Record a user interaction for learning"""
    interaction = UserInteraction(
        user_id=user_id,
        post_id=post_id,
        interaction_type=interaction_type,
        weight=weight
    )
    db.add(interaction)
    await db.flush()

    # Update user interests based on post hashtags
    from sqlalchemy import text
    post_result = await db.execute(
        text("SELECT caption FROM posts WHERE id = :post_id"),
        {"post_id": post_id}
    )
    post = post_result.fetchone()
    if post and post[0]:
        import re
        hashtags = re.findall(r'#(\w+)', post[0].lower())
        await update_user_interests(db, user_id, hashtags, weight)

    return {"status": "recorded"}

@app.get("/health")
async def health():
    return {"status": "healthy", "service": "recommendation-service"}

