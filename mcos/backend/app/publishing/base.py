from abc import ABC, abstractmethod
from app.models.database import ConnectedAccount
from app.publishing.models import PublishingResult
from typing import Dict, Any

class PlatformPublisher(ABC):
    @property
    @abstractmethod
    def platform_name(self) -> str:
        """The identifier for this platform (e.g., 'linkedin', 'x_twitter')"""
        pass

    @abstractmethod
    def validate_connection(self, account: ConnectedAccount) -> bool:
        """Validates that the stored OAuth token is valid, refreshing if needed."""
        pass

    @abstractmethod
    def publish(self, account: ConnectedAccount, campaign_id: str, content: Dict[str, Any]) -> PublishingResult:
        """Publishes the content to the platform using the account's credentials."""
        pass
