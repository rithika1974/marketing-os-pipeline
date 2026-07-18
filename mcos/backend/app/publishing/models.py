from dataclasses import dataclass
from typing import Optional

@dataclass
class PublishingResult:
    success: bool
    platform: str
    campaign_id: str
    message: str = ""
    external_post_id: Optional[str] = None
    retryable: bool = False
