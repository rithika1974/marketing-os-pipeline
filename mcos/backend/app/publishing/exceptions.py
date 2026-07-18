class PublishingException(Exception):
    """Base exception for all publishing errors."""
    pass

class OAuthTokenExpiredError(PublishingException):
    """Raised when the stored OAuth token is expired and cannot be refreshed."""
    pass

class PlatformAPIError(PublishingException):
    """Raised when the target platform API returns an error response."""
    pass

class RateLimitExceededError(PublishingException):
    """Raised when the platform rate limit is exceeded."""
    pass
