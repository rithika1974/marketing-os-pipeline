from typing import Dict, Any, List
import logging
from app.models.database import ConnectedAccount
from app.publishing.base import PlatformPublisher
from app.publishing.models import PublishingResult
from app.publishing.exceptions import PublishingException
from app.publishing.linkedin import LinkedInPublisher
from app.publishing.twitter import TwitterPublisher

logger = logging.getLogger(__name__)

class PublishingManager:
    """
    Factory and orchestration layer for publishing. The Celery scheduler
    uses this class to publish campaigns without needing to know platform specifics.
    """
    def __init__(self):
        self._publishers: Dict[str, PlatformPublisher] = {}
        self._register_default_publishers()

    def _register_default_publishers(self):
        self.register(LinkedInPublisher())
        self.register(TwitterPublisher())

    def register(self, publisher: PlatformPublisher):
        self._publishers[publisher.platform_name] = publisher

    def publish_campaign(self, account: ConnectedAccount, campaign_id: str, content: Dict[str, Any]) -> PublishingResult:
        publisher = self._publishers.get(account.platform)
        
        if not publisher:
            return PublishingResult(
                success=False,
                platform=account.platform,
                campaign_id=campaign_id,
                message=f"No publisher registered for platform '{account.platform}'.",
                retryable=False
            )
            
        try:
            if not publisher.validate_connection(account):
                return PublishingResult(
                    success=False,
                    platform=account.platform,
                    campaign_id=campaign_id,
                    message="OAuth connection validation failed.",
                    retryable=True
                )
                
            result = publisher.publish(account, campaign_id, content)
            return result
            
        except PublishingException as pe:
            logger.error(f"Publishing exception for {account.platform}: {pe}")
            return PublishingResult(
                success=False,
                platform=account.platform,
                campaign_id=campaign_id,
                message=str(pe),
                retryable=True
            )
        except Exception as e:
            logger.exception(f"Unexpected error publishing to {account.platform}: {e}")
            return PublishingResult(
                success=False,
                platform=account.platform,
                campaign_id=campaign_id,
                message=f"Unexpected error: {str(e)}",
                retryable=False
            )
