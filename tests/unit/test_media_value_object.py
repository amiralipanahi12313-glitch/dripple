"""
Unit tests for Media value object.
"""

import pytest
from app.domain.value_objects.media import Media


class TestMediaValueObject:

    def test_create_image_media(self):
        """Test creating image media."""
        media = Media(url="photo.jpg", media_type="image")
        assert media.url == "photo.jpg"
        assert media.media_type == "image"
        assert media.is_image is True
        assert media.is_video is False
        assert media.is_audio is False

    def test_create_video_media(self):
        """Test creating video media."""
        media = Media(url="video.mp4", media_type="video", duration_seconds=30.5)
        assert media.media_type == "video"
        assert media.is_video is True
        assert media.duration_seconds == 30.5

    def test_create_audio_media(self):
        """Test creating audio media."""
        media = Media(url="song.mp3", media_type="audio")
        assert media.media_type == "audio"
        assert media.is_audio is True

    def test_invalid_media_type(self):
        """Test invalid media type raises error."""
        with pytest.raises(ValueError, match="Invalid media type"):
            Media(url="file.pdf", media_type="document")

    def test_aspect_ratio(self):
        """Test aspect ratio calculation."""
        media = Media(url="img.jpg", width=1920, height=1080)
        assert media.aspect_ratio == 1.7778

    def test_aspect_ratio_zero_height(self):
        """Test aspect ratio with zero height."""
        media = Media(url="img.jpg", width=1920, height=0)
        assert media.aspect_ratio is None

    def test_to_dict(self):
        """Test serialization to dictionary."""
        media = Media(
            url="photo.jpg",
            media_type="image",
            thumbnail_url="thumb.jpg",
            width=800,
            height=600,
            size_bytes=102400,
            order=2
        )
        d = media.to_dict()
        assert d["url"] == "photo.jpg"
        assert d["media_type"] == "image"
        assert d["thumbnail_url"] == "thumb.jpg"
        assert d["width"] == 800
        assert d["height"] == 600
        assert d["order"] == 2
