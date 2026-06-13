"""
Unit tests for Post domain entity.
Tests all business rules and entity methods.
"""

import pytest
from datetime import datetime, timezone, timedelta
from app.domain.entities.post import Post
from app.domain.value_objects.caption import Caption
from app.domain.value_objects.media import Media
from app.domain.value_objects.location import Location
from app.domain.enums.post_type import PostType


class TestPostEntity:

    def test_create_regular_post(self):
        """Test creating a regular post."""
        post = Post(
            user_id=1,
            caption=Caption("Hello world"),
            post_type=PostType.REGULAR
        )
        assert post.user_id == 1
        assert str(post.caption) == "Hello world"
        assert post.post_type == PostType.REGULAR
        assert post.is_deleted is False
        assert post.view_count == 0
        assert post.likes_count == 0

    def test_create_story_auto_expiry(self):
        """Test story gets automatic 24-hour expiry."""
        post = Post(
            user_id=1,
            post_type=PostType.STORY
        )
        assert post.expires_at is not None
        diff = post.expires_at - datetime.now(timezone.utc)
        assert timedelta(hours=23, minutes=55) < diff < timedelta(hours=24, minutes=5)

    def test_create_reel_requires_video(self):
        """Test reel must contain only videos."""
        media_list = [Media(url="video.mp4", media_type="video")]
        post = Post(
            user_id=1,
            post_type=PostType.REEL,
            media_list=media_list
        )
        assert len(post.media_list) == 1

    def test_reel_rejects_non_video(self):
        """Test reel rejects non-video media."""
        media_list = [Media(url="photo.jpg", media_type="image")]
        with pytest.raises(ValueError, match="Reels must contain only videos"):
            Post(user_id=1, post_type=PostType.REEL, media_list=media_list)

    def test_max_media_limit(self):
        """Test maximum 10 media items per post."""
        media_list = [Media(url=f"img{i}.jpg") for i in range(11)]
        with pytest.raises(ValueError, match="Maximum 10 media items"):
            Post(user_id=1, media_list=media_list)

    def test_soft_delete(self):
        """Test soft delete marks post as deleted."""
        post = Post(user_id=1)
        assert post.is_deleted is False
        post.soft_delete()
        assert post.is_deleted is True

    def test_increment_view(self):
        """Test view counter increments."""
        post = Post(user_id=1)
        assert post.view_count == 0
        post.increment_view()
        assert post.view_count == 1
        post.increment_view()
        assert post.view_count == 2

    def test_like_and_unlike(self):
        """Test like and unlike operations."""
        post = Post(user_id=1)
        post.like()
        assert post.likes_count == 1
        post.like()
        assert post.likes_count == 2
        post.unlike()
        assert post.likes_count == 1
        post.unlike()
        assert post.likes_count == 0
        post.unlike()
        assert post.likes_count == 0

    def test_is_expired(self):
        """Test expiry check."""
        post = Post(user_id=1, post_type=PostType.STORY)
        assert post.is_expired() is False
        post.expires_at = datetime.now(timezone.utc) - timedelta(hours=1)
        assert post.is_expired() is True

    def test_can_be_viewed_by_owner(self):
        """Test owner can view their own post."""
        post = Post(user_id=1)
        assert post.can_be_viewed_by(1) is True

    def test_cannot_view_deleted_post(self):
        """Test deleted post cannot be viewed."""
        post = Post(user_id=1)
        post.soft_delete()
        assert post.can_be_viewed_by(2) is False

    def test_to_dict(self):
        """Test entity serialization."""
        post = Post(
            id=1,
            user_id=5,
            caption=Caption("Test"),
            post_type=PostType.REGULAR
        )
        d = post.to_dict()
        assert d["id"] == 1
        assert d["user_id"] == 5
        assert d["caption"] == "Test"
        assert d["post_type"] == "regular"
