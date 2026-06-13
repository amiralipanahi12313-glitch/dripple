"""
Create Post Use Case
Implements the business logic for creating a new post.
"""
from dataclasses import dataclass
from typing import List, Optional
from app.domain.entities.post import Post
from app.domain.value_objects.caption import Caption
from app.domain.value_objects.media import Media
from app.domain.value_objects.location import Location
from app.domain.enums.post_type import PostType
from app.application.interfaces.post_repository import IPostRepository
from app.application.interfaces.hashtag_repository import IHashtagRepository


@dataclass
class CreatePostRequest:
    """Input DTO for creating a post."""
    user_id: int
    caption_text: str = ""
    media_urls: List[str] = None
    post_type: str = "regular"
    location_name: str = ""
    location_lat: Optional[float] = None
    location_lng: Optional[float] = None

    def __post_init__(self):
        if self.media_urls is None:
            self.media_urls = []


@dataclass
class CreatePostResponse:
    """Output DTO after creating a post."""
    post_id: int
    user_id: int
    caption: str
    media_count: int
    post_type: str
    created_at: str
    hashtags: List[str]


class CreatePostUseCase:
    """Use case for creating a new post."""

    def __init__(
        self,
        post_repository: IPostRepository,
        hashtag_repository: IHashtagRepository
    ):
        self.post_repository = post_repository
        self.hashtag_repository = hashtag_repository

    async def execute(self, request: CreatePostRequest) -> CreatePostResponse:
        """Execute the create post use case."""

        # Build value objects
        caption = Caption(request.caption_text)

        media_list = [
            Media(url=url, order=i)
            for i, url in enumerate(request.media_urls)
        ]

        location = None
        if request.location_name or request.location_lat:
            location = Location(
                name=request.location_name,
                latitude=request.location_lat,
                longitude=request.location_lng
            )

        # Map post type
        post_type_map = {
            "regular": PostType.REGULAR,
            "story": PostType.STORY,
            "reel": PostType.REEL,
            "audio": PostType.AUDIO
        }
        post_type = post_type_map.get(request.post_type, PostType.REGULAR)

        # Create entity
        post = Post(
            user_id=request.user_id,
            caption=caption,
            media_list=media_list,
            post_type=post_type,
            location=location
        )

        # Persist
        saved_post = await self.post_repository.save(post)

        # Process hashtags
        hashtags = caption.hashtags
        if hashtags:
            await self.hashtag_repository.increment_counts(hashtags)

        return CreatePostResponse(
            post_id=saved_post.id,
            user_id=saved_post.user_id,
            caption=str(saved_post.caption),
            media_count=len(saved_post.media_list),
            post_type=saved_post.post_type.value,
            created_at=saved_post.created_at.isoformat(),
            hashtags=hashtags
        )
