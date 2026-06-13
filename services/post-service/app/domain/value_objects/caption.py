"""
Caption Value Object - Immutable value object for post captions
"""
import re
from dataclasses import dataclass
from typing import List


@dataclass(frozen=True)
class Caption:
    """Immutable caption value object with built-in validation and hashtag extraction."""

    text: str = ""

    def __post_init__(self):
        """Validate caption on creation."""
        if len(self.text) > 2200:
            raise ValueError(f"Caption cannot exceed 2200 characters (got {len(self.text)})")

    @property
    def hashtags(self) -> List[str]:
        """Extract hashtags from caption."""
        return re.findall(r'#(\w+)', self.text.lower())

    @property
    def mentions(self) -> List[str]:
        """Extract @mentions from caption."""
        return re.findall(r'@(\w+)', self.text)

    @property
    def is_empty(self) -> bool:
        """Check if caption is empty."""
        return not self.text.strip()

    @property
    def word_count(self) -> int:
        """Count words in caption."""
        return len(self.text.split())

    def truncated(self, max_length: int = 150) -> str:
        """Return truncated version of caption."""
        if len(self.text) <= max_length:
            return self.text
        return self.text[:max_length] + "..."

    def __str__(self) -> str:
        return self.text

    def __len__(self) -> int:
        return len(self.text)
