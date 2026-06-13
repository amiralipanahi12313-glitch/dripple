"""
Recommendation Service
Generates personalized content and user recommendations.
"""

import numpy as np
from typing import List, Dict, Optional
from datetime import datetime, timezone, timedelta
import logging

logger = logging.getLogger(__name__)


class RecommendationService:
    """Content recommendation engine using collaborative and content-based filtering."""

    def __init__(self, embedding_service):
        self.embedding_service = embedding_service

    async def get_feed_recommendations(
        self,
        user_id: int,
        user_interests: Dict[str, float],
        recent_interactions: List[int],
        candidate_posts: List[dict],
        limit: int = 20
    ) -> List[dict]:
        """
        Generate personalized feed recommendations.
        Uses interest matching, diversity, and freshness scoring.
        """
        scored_posts = []

        for post in candidate_posts:
            score = await self._calculate_post_score(
                post=post,
                user_interests=user_interests,
                recent_interactions=recent_interactions
            )
            scored_posts.append({**post, "score": score})

        # Sort by score descending
        scored_posts.sort(key=lambda x: x["score"], reverse=True)

        # Apply diversity - avoid showing too many similar posts
        diversified = await self._apply_diversity(scored_posts[:limit * 2])

        return diversified[:limit]

    async def _calculate_post_score(
        self,
        post: dict,
        user_interests: Dict[str, float],
        recent_interactions: List[int]
    ) -> float:
        """Calculate composite score for a post."""
        score = 0.0

        # 1. Interest matching (40%)
        post_hashtags = post.get("hashtags", [])
        if post_hashtags and user_interests:
            interest_score = sum(
                user_interests.get(tag, 0) for tag in post_hashtags
            ) / max(len(post_hashtags), 1)
            score += interest_score * 0.4

        # 2. Engagement rate (30%)
        likes = post.get("likes_count", 0)
        comments = post.get("comments_count", 0)
        views = post.get("view_count", 1)
        engagement = (likes * 2 + comments * 3) / max(views, 1)
        score += min(engagement, 1.0) * 0.3

        # 3. Freshness (20%)
        created_at = post.get("created_at")
        if created_at:
            age_hours = (datetime.now(timezone.utc) - created_at).total_seconds() / 3600
            freshness = 1.0 / (1.0 + age_hours / 24)
            score += freshness * 0.2

        # 4. Creator affinity (10%)
        creator_id = post.get("user_id")
        if creator_id and recent_interactions:
            affinity = await self._calculate_creator_affinity(creator_id, recent_interactions)
            score += affinity * 0.1

        return round(score, 4)

    async def _calculate_creator_affinity(self, creator_id: int, recent_interactions: List[int]) -> float:
        """Calculate user's affinity to a content creator."""
        # Simplified - in production, query interaction history
        return 0.5

    async def _apply_diversity(self, posts: List[dict]) -> List[dict]:
        """Apply diversity to avoid showing too many similar posts."""
        if len(posts) <= 3:
            return posts

        diversified = [posts[0]]
        seen_hashtags = set(posts[0].get("hashtags", []))

        for post in posts[1:]:
            post_tags = set(post.get("hashtags", []))
            overlap = len(post_tags & seen_hashtags) / max(len(post_tags), 1)

            if overlap < 0.5 or len(diversified) >= len(posts) * 0.7:
                diversified.append(post)
                seen_hashtags.update(post_tags)

        return diversified

    async def get_friend_suggestions(
        self,
        user_id: int,
        current_friends: List[int],
        limit: int = 10
    ) -> List[dict]:
        """Generate friend suggestions based on social graph."""
        # Simplified - in production, use graph algorithms
        suggestions = []

        # 1. Friends of friends
        # 2. Users with similar interests
        # 3. Users in same location

        return suggestions[:limit]

    async def get_trending_topics(self, hours: int = 24, limit: int = 10) -> List[dict]:
        """Detect trending hashtags and topics."""
        # In production, analyze recent posts for frequency spikes
        return []

    async def get_trending_posts(self, hours: int = 24, limit: int = 20) -> List[dict]:
        """Get trending posts based on engagement velocity."""
        return []
