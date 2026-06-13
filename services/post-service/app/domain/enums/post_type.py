"""Post Type Enum"""
from enum import Enum


class PostType(str, Enum):
    REGULAR = "regular"
    STORY = "story"
    REEL = "reel"
    AUDIO = "audio"
