"""
Integration tests for Post Repository with real database.
"""

import pytest
from app.infrastructure.repositories.post_repository_impl import PostRepositoryImpl
from app.domain.entities.post import Post
from app.domain.value_objects.caption import Caption
from app.domain.value_objects.media import Media
from app.domain.enums.post_type import PostType


@pytest.mark.asyncio
class TestPostRepository:

    async def test_save_and_find_post(self, db_session):
        """Test saving and retrieving a post."""
        repo = PostRepositoryImpl()
        repo._get_session = lambda: db_session

        post = Post(
            user_id=1,
            caption=Caption("Integration test post"),
            media_list=[Media(url="test.jpg")],
            post_type=PostType.REGULAR
        )

        saved = await repo.save(post)
        assert saved.id is not None

        found = await repo.find_by_id(saved.id)
        assert found is not None
        assert found.user_id == 1
        assert str(found.caption) == "Integration test post"

    async def test_soft_delete_post(self, db_session):
        """Test soft deleting a post."""
        repo = PostRepositoryImpl()
        repo._get_session = lambda: db_session

        post = Post(user_id=1, caption=Caption("To be deleted"))
        saved = await repo.save(post)

        deleted = await repo.soft_delete(saved.id, user_id=1)
        assert deleted is True

        found = await repo.find_by_id(saved.id)
        assert found is None

    async def test_soft_delete_wrong_user(self, db_session):
        """Test soft delete by non-owner fails."""
        repo = PostRepositoryImpl()
        repo._get_session = lambda: db_session

        post = Post(user_id=1, caption=Caption("My post"))
        saved = await repo.save(post)

        deleted = await repo.soft_delete(saved.id, user_id=999)
        assert deleted is False

    async def test_get_feed(self, db_session):
        """Test retrieving feed posts."""
        repo = PostRepositoryImpl()
        repo._get_session = lambda: db_session

        for i in range(5):
            post = Post(user_id=i + 1, caption=Caption(f"Post {i}"))
            await repo.save(post)

        feed = await repo.get_feed(user_id=1, limit=3)
        assert len(feed) <= 3

    async def test_find_by_id_not_found(self, db_session):
        """Test finding non-existent post returns None."""
        repo = PostRepositoryImpl()
        repo._get_session = lambda: db_session

        found = await repo.find_by_id(99999)
        assert found is None
