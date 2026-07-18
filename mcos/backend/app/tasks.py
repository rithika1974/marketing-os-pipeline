from app.publishing.manager import PublishingManager
import json
from app.celery_app import celery_app
from app.models.database import SessionLocal, Campaign as DBCampaign, BusinessEvent as DBEvent, ConnectedAccount
from app.models.enums import CampaignStatus
from app.ai_engine import (
    CFG,
    KNOWLEDGE_INGESTOR,
    IMAGE_INGESTOR,
    EVENT_CAMPAIGN_SERVICE,
    IMAGE_PROMPT_SERVICE,
    IMAGE_GEN_SERVICE,
    PLATFORM_SERVICE,
    PACKAGE_SERVICE,
    BusinessEvent as AIBusinessEvent
)
import logging
from pathlib import Path
import datetime

logger = logging.getLogger(__name__)

@celery_app.task(name="app.tasks.ingest_knowledge")
def task_ingest_knowledge(filepath: str):
    logger.info(f"Ingesting knowledge file: {filepath}")
    path = Path(filepath)
    if path.exists():
        KNOWLEDGE_INGESTOR.ingest_file(path)
    return True

@celery_app.task(name="app.tasks.ingest_brand_asset")
def task_ingest_brand_asset(filepath: str):
    logger.info(f"Ingesting brand asset: {filepath}")
    path = Path(filepath)
    if path.exists():
        IMAGE_INGESTOR.ingest_image(path)
    return True

@celery_app.task(name="app.tasks.generate_event_campaign")
def task_generate_event_campaign(db_campaign_id: str):
    db = SessionLocal()
    campaign_db = db.query(DBCampaign).filter(DBCampaign.id == db_campaign_id).first()
    if not campaign_db:
        db.close()
        return

    event_db = db.query(DBEvent).filter(DBEvent.id == campaign_db.event_id).first()
    if not event_db:
        campaign_db.status = CampaignStatus.FAILED.value
        db.commit()
        db.close()
        return

    ai_event = AIBusinessEvent(
        event_id=event_db.id,
        title=event_db.title,
        description=event_db.description,
        date=event_db.date,
        target_audience=event_db.target_audience,
        priority="high"
    )

    try:
        campaign_concept = EVENT_CAMPAIGN_SERVICE.generate_from_event(ai_event)
        image_prompt = IMAGE_PROMPT_SERVICE.generate(campaign_concept)
        image_path = IMAGE_GEN_SERVICE.generate(image_prompt, campaign_concept)
        platform_content = PLATFORM_SERVICE.generate(campaign_concept)
        
        package = PACKAGE_SERVICE.assemble(
            campaign_concept,
            image_prompt,
            platform_content,
            image_path,
            ai_event
        )

        from dataclasses import asdict
        campaign_db.package_data = asdict(package)
        campaign_db.status = CampaignStatus.PENDING_APPROVAL.value
        db.commit()
    except Exception as e:
        logger.error(f"Failed generating campaign: {e}")
        campaign_db.status = CampaignStatus.FAILED.value
        db.commit()
    finally:
        db.close()

@celery_app.task(name="app.tasks.run_scheduler")
def task_run_scheduler():
    logger.info("Running publisher scheduler check...")
    db = SessionLocal()
    publishing_manager = PublishingManager()
    try:
        approved_campaigns = db.query(DBCampaign).filter(DBCampaign.status == CampaignStatus.APPROVED.value).all()
        for campaign in approved_campaigns:
            if not campaign.package_data:
                continue
            
            logger.info(f"Publishing campaign {campaign.id} to connected accounts...")
            platform_content = campaign.package_data.get('platform_content', {})
            
            accounts = db.query(ConnectedAccount).all()
            if not accounts:
                logger.warning(f"No accounts connected. Failing publish for campaign {campaign.id}")
                campaign.status = CampaignStatus.FAILED.value
                continue
                
            all_success = True
            for account in accounts:
                # Only publish if content for that platform exists
                if not platform_content.get(account.platform):
                    continue
                    
                campaign.status = CampaignStatus.PUBLISHING.value
                db.commit()
                
                result = publishing_manager.publish_campaign(account, campaign.id, platform_content)
                
                if not result.success:
                    logger.error(f"Publishing failed for {account.platform}: {result.message}")
                    all_success = False
                    
            if all_success:
                campaign.status = CampaignStatus.PUBLISHED.value
                logger.info(f"Campaign {campaign.id} successfully published to all targets.")
            else:
                campaign.status = CampaignStatus.FAILED.value
                
        db.commit()
    except Exception as e:
        logger.error(f"Scheduler error: {e}")
    finally:
        db.close()

celery_app.conf.beat_schedule = {
    'run-scheduler-every-minute': {
        'task': 'app.tasks.run_scheduler',
        'schedule': 60.0,
    },
}
