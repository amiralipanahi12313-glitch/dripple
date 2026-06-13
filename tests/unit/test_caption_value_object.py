"""
Unit tests for Caption value object.
"""

import pytest
from app.domain.value_objects.caption import Caption


class TestCaptionValueObject:

    def test_create_valid_caption(self):
        """Test creating a valid caption."""
        caption = Caption("Hello world")
        assert str(caption) == "Hello world"
        assert caption.is_empty is False

    def test_create_empty_caption(self):
        """Test creating an empty caption."""
        caption = Caption("")
        assert str(caption) == ""
        assert caption.is_empty is True

    def test_caption_max_length(self):
        """Test caption length limit."""
        long_text = "a" * 2201
        with pytest.raises(ValueError, match="Caption cannot exceed 2200"):
            Caption(long_text)

    def test_caption_at_max_length(self):
        """Test caption at exactly max length."""
        long_text = "a" * 2200
        caption = Caption(long_text)
        assert len(str(caption)) == 2200

    def test_extract_hashtags(self):
        """Test hashtag extraction from caption."""
        caption = Caption("Hello #world this is #awesome #WORLD")
        hashtags = caption.hashtags
        assert "world" in hashtags
        assert "awesome" in hashtags
        assert len(hashtags) == 3

    def test_extract_mentions(self):
        """Test mention extraction from caption."""
        caption = Caption("Hello @john and @jane_doe")
        mentions = caption.mentions
        assert "john" in mentions
        assert "jane_doe" in mentions

    def test_word_count(self):
        """Test word counting."""
        caption = Caption("Hello world from Dripple")
        assert caption.word_count == 4

    def test_truncated(self):
        """Test caption truncation."""
        long_caption = Caption("a" * 200)
        truncated = long_caption.truncated(50)
        assert len(truncated) == 53
        assert truncated.endswith("...")

    def test_immutability(self):
        """Test caption is immutable (frozen dataclass)."""
        caption = Caption("Hello")
        with pytest.raises(Exception):
            caption.text = "World"
