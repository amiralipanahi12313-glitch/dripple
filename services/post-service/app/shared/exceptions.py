"""Custom Exceptions for Post Service"""

class PostServiceError(Exception):
    """Base exception for Post Service."""
    pass

class PostNotFoundError(PostServiceError):
    """Post not found."""
    pass

class UnauthorizedError(PostServiceError):
    """User not authorized."""
    pass

class InvalidPostTypeError(PostServiceError):
    """Invalid post type."""
    pass

class CaptionTooLongError(PostServiceError):
    """Caption exceeds maximum length."""
    pass

class MediaLimitExceededError(PostServiceError):
    """Too many media items."""
    pass

class PostAlreadyDeletedError(PostServiceError):
    """Post already deleted."""
    pass
