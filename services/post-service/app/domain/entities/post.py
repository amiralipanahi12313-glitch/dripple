"""
Post Entity - Core domain entity with business rules
"""
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from typing import List, Optional
from app.domain.value_objects.caption import Caption
from app.domain.value_objects.media import Media
from app.domain.value_objects.location import Location
from app.domain.enums.post_type import PostType


@dataclass
class Post:
    """Rich domain entity for Post with all business rules."""

    id: Optional[int] = None
    user_id: int = 0
    caption: Caption = field(default_factory=lambda: Caption(""))
    media_list: List[Media] = field(default_factory=list)
    post_type: PostType = PostType.REGULAR
    location: Optional[Location] = None
    view_count: int = 0
    likes_count: int = 0
    comments_count: int = 0
    bookmarks_count: int = 0
    is_deleted: bool = False
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None

    def __post_init__(self):
        """Validate business rules after initialization."""
        self._validate()

    def _validate(self):
        """Validate entity invariants."""
        if self.post_type == PostType.STORY and not self.expires_at:
            self.expires_at = datetime.now(timezone.utc) + timedelta(hours=24)
        if len(self.media_list) > 10:
            raise ValueError("Maximum 10 media items per post")
        if self.post_type == PostType.REEL and self.media_list:
            if not all(m.is_video for m in self.media_list):
                raise ValueError("Reels must contain only videos")

    def soft_delete(self):
        """Soft delete the post."""
        self.is_deleted = True
        self.updated_at = datetime.now(timezone.utc)

    def increment_view(self):
        """Increment view counter."""
        self.view_count += 1

    def like(self):
        """Add a like."""
        self.likes_count += 1

    def unlike(self):
        """Remove a like."""
        self.likes_count = max(0, self.likes_count - 1)

    def add_comment(self):
        """Increment comment count."""
        self.comments_count += 1

    def bookmark(self):
        """Add a bookmark."""
        self.bookmarks_count += 1

    def unbookmark(self):
        """Remove a bookmark."""
        self.bookmarks_count = max(0, self.bookmarks_count - 1)

    def is_expired(self) -> bool:
        """Check if post has expired."""
        if not self.expires_at:
            return False
        return datetime.now(timezone.utc) > self.expires_at

    def can_be_viewed_by(self, user_id: int) -> bool:
        """Check if post can be viewed by a specific user."""
        if self.is_deleted:
            return False
        if self.is_expired() and self.post_type == PostType.STORY:
            return self.user_id == user_id
        return True

    def to_dict(self) -> dict:
        """Convert entity to dictionary."""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "caption": str(self.caption),
            "media_list": [m.to_dict() for m in self.media_list],
            "post_type": self.post_type.value,
            "location": self.location.to_dict() if self.location else None,
            "view_count": self.view_count,
            "likes_count": self.likes_count,
            "comments_count": self.comments_count,
            "bookmarks_count": self.bookmarks_count,
            "is_deleted": self.is_deleted,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None
        }
