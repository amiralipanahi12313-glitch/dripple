"""
Post Repository Interface (Port)
Defines the contract for post persistence.
"""
from abc import ABC, abstractmethod
from typing import Optional, List
from app.domain.entities.post import Post


class IPostRepository(ABC):
    """Abstract interface for Post repository."""

    @abstractmethod
    async def save(self, post: Post) -> Post:
        """Save a new post."""
        pass

    @abstractmethod
    async def update(self, post: Post) -> Post:
        """Update an existing post."""
        pass

    @abstractmethod
    async def find_by_id(self, post_id: int) -> Optional[Post]:
        """Find post by ID."""
        pass

    @abstractmethod
    async def find_by_user(
        self, user_id: int, limit: int = 20, offset: int = 0
    ) -> List[Post]:
        """Find posts by user ID."""
        pass

    @abstractmethod
    async def soft_delete(self, post_id: int, user_id: int) -> bool:
        """Soft delete a post."""
        pass

    @abstractmethod
    async def get_feed(
        self, user_id: int, limit: int = 20, offset: int = 0
    ) -> List[Post]:
        """Get personalized feed posts."""
        pass

    @abstractmethod
    async def get_trending(
        self, limit: int = 20, hours: int = 24
    ) -> List[Post]:
        """Get trending posts."""
        pass

    @abstractmethod
    async def search(
        self, query: str, limit: int = 20, offset: int = 0
    ) -> List[Post]:
        """Search posts by text."""
        pass
