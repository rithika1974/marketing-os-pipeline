import json
from app.celery_app import celery_app
from app.models.database import SessionLocal, Campaign as DBCampaign, BusinessEvent as DBEvent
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
        campaign_db.status = "failed"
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
        campaign_db.status = "pending_review"
        db.commit()
    except Exception as e:
        logger.error(f"Failed generating campaign: {e}")
        campaign_db.status = "failed"
        db.commit()
    finally:
        db.close()

@celery_app.task(name="app.tasks.run_scheduler")
def task_run_scheduler():
    logger.info("Running publisher scheduler check...")
    db = SessionLocal()
    try:
        # For MVP: find approved campaigns that haven't been published
        approved_campaigns = db.query(DBCampaign).filter(DBCampaign.status == "approved").all()
        for campaign in approved_campaigns:
            # Here we would check the package_data for scheduling_suggestions
            # If the scheduled time is now/past, we publish.
            # We mock the publishing via OAuth token for MVP:
            logger.info(f"Publishing campaign {campaign.id} to connected accounts...")
            
            # Check accounts
            accounts = db.query(ConnectedAccount).all()
            if not accounts:
                logger.warning(f"No accounts connected. Failing publish for campaign {campaign.id}")
                campaign.status = "failed"
                continue
                
            # If successful:
            campaign.status = "published"
            logger.info(f"Campaign {campaign.id} successfully published.")
            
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
