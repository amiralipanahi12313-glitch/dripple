"""
Unit tests for PostType enum.
"""

from app.domain.enums.post_type import PostType


class TestPostTypeEnum:

    def test_enum_values(self):
        """Test all enum values exist."""
        assert PostType.REGULAR.value == "regular"
        assert PostType.STORY.value == "story"
        assert PostType.REEL.value == "reel"
        assert PostType.AUDIO.value == "audio"

    def test_enum_from_string(self):
        """Test creating enum from string."""
        assert PostType("regular") == PostType.REGULAR
        assert PostType("story") == PostType.STORY
        assert PostType("reel") == PostType.REEL
        assert PostType("audio") == PostType.AUDIO

    def test_invalid_enum_value(self):
        """Test invalid enum value raises error."""
        with pytest.raises(ValueError):
            PostType("invalid")

    def test_enum_count(self):
        """Test total number of post types."""
        assert len(PostType) == 4
