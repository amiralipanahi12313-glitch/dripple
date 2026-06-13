"""
Media Value Object - Represents a single media item in a post
"""
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Media:
    """Immutable media value object."""

    url: str
    media_type: str = "image"  # image, video, audio
    thumbnail_url: Optional[str] = None
    width: Optional[int] = None
    height: Optional[int] = None
    duration_seconds: Optional[float] = None
    size_bytes: Optional[int] = None
    order: int = 0

    def __post_init__(self):
        """Validate media type."""
        valid_types = {"image", "video", "audio"}
        if self.media_type not in valid_types:
            raise ValueError(f"Invalid media type: {self.media_type}")

    @property
    def is_video(self) -> bool:
        return self.media_type == "video"

    @property
    def is_image(self) -> bool:
        return self.media_type == "image"

    @property
    def is_audio(self) -> bool:
        return self.media_type == "audio"

    @property
    def aspect_ratio(self) -> Optional[float]:
        if self.width and self.height and self.height > 0:
            return round(self.width / self.height, 4)
        return None

    def to_dict(self) -> dict:
        return {
            "url": self.url,
            "media_type": self.media_type,
            "thumbnail_url": self.thumbnail_url,
            "width": self.width,
            "height": self.height,
            "duration_seconds": self.duration_seconds,
            "size_bytes": self.size_bytes,
            "order": self.order
        }
