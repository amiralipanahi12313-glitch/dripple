"""
Post Repository Implementation
Concrete implementation using SQLAlchemy async.
"""
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, and_, or_, func, text
from typing import Optional, List
from datetime import datetime, timezone, timedelta
from app.infrastructure.repositories.base import BaseRepository
from app.database import async_session_factory
from app.domain.entities.post import Post as PostEntity
from app.domain.value_objects.caption import Caption
from app.domain.value_objects.media import Media
from app.domain.value_objects.location import Location
from app.domain.enums.post_type import PostType
from app.application.interfaces.post_repository import IPostRepository
from app.shared.logger import get_logger

logger = get_logger(__name__)


class PostRepositoryImpl(IPostRepository):
    """SQLAlchemy implementation of Post repository."""

    async def _get_session(self) -> AsyncSession:
        return async_session_factory()

    async def save(self, post: PostEntity) -> PostEntity:
        """Save a new post entity to database."""
        async with await self._get_session() as session:
            from app.database import Post as PostModel

            db_post = PostModel(
                user_id=post.user_id,
                caption=str(post.caption),
                media_urls=[m.to_dict() for m in post.media_list],
                is_story=post.post_type == PostType.STORY,
                is_reel=post.post_type == PostType.REEL,
                is_audio=post.post_type == PostType.AUDIO,
                location_name=post.location.name if post.location else "",
                location_lat=post.location.latitude if post.location else None,
                location_lng=post.location.longitude if post.location else None,
                expires_at=post.expires_at,
                created_at=post.created_at
            )

            session.add(db_post)
            await session.flush()
            await session.refresh(db_post)

            post.id = db_post.id
            return post

    async def find_by_id(self, post_id: int) -> Optional[PostEntity]:
        """Find post by ID."""
        async with await self._get_session() as session:
            from app.database import Post as PostModel
            result = await session.execute(
                select(PostModel).where(PostModel.id == post_id, PostModel.deleted == False)
            )
            db_post = result.scalar_one_or_none()

            if not db_post:
                return None

            return self._to_entity(db_post)

    async def soft_delete(self, post_id: int, user_id: int) -> bool:
        """Soft delete a post."""
        async with await self._get_session() as session:
            from app.database import Post as PostModel
            result = await session.execute(
                select(PostModel).where(
                    PostModel.id == post_id,
                    PostModel.user_id == user_id,
                    PostModel.deleted == False
                )
            )
            db_post = result.scalar_one_or_none()

            if not db_post:
                return False

            db_post.deleted = True
            db_post.updated_at = datetime.now(timezone.utc)
            await session.flush()
            return True

    async def get_feed(
        self, user_id: int, limit: int = 20, offset: int = 0
    ) -> List[PostEntity]:
        """Get personalized feed."""
        async with await self._get_session() as session:
            from app.database import Post as PostModel

            result = await session.execute(
                select(PostModel)
                .where(
                    and_(
                        PostModel.deleted == False,
                        PostModel.is_story == False,
                        or_(
                            PostModel.expires_at == None,
                            PostModel.expires_at > datetime.now(timezone.utc)
                        )
                    )
                )
                .order_by(desc(PostModel.created_at))
                .limit(limit)
                .offset(offset)
            )
            posts = result.scalars().all()
            return [self._to_entity(p) for p in posts]

    def _to_entity(self, db_post) -> PostEntity:
        """Map database model to domain entity."""
        caption = Caption(db_post.caption or "")

        media_list = []
        if db_post.media_urls:
            for i, m in enumerate(db_post.media_urls):
                if isinstance(m, dict):
                    media_list.append(Media(
                        url=m.get("url", ""),
                        media_type=m.get("media_type", "image"),
                        order=i
                    ))

        location = None
        if db_post.location_name:
            location = Location(
                name=db_post.location_name,
                latitude=db_post.location_lat,
                longitude=db_post.location_lng
            )

        post_type = PostType.REGULAR
        if db_post.is_story:
            post_type = PostType.STORY
        elif db_post.is_reel:
            post_type = PostType.REEL
        elif db_post.is_audio:
            post_type = PostType.AUDIO

        return PostEntity(
            id=db_post.id,
            user_id=db_post.user_id,
            caption=caption,
            media_list=media_list,
            post_type=post_type,
            location=location,
            view_count=db_post.view_count or 0,
            likes_count=getattr(db_post, 'likes_count', 0),
            comments_count=getattr(db_post, 'comments_count', 0),
            bookmarks_count=getattr(db_post, 'bookmarks_count', 0),
            is_deleted=db_post.deleted or False,
            created_at=db_post.created_at,
            updated_at=getattr(db_post, 'updated_at', None),
            expires_at=db_post.expires_at
        )
