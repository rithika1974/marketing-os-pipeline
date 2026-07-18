from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
from app.models.database import SessionLocal, BusinessEvent, Campaign, KnowledgeDocument, BrandAsset, ConnectedAccount, User
from app.models.enums import CampaignStatus
from app.auth import get_current_user, get_db
from app.tasks import task_ingest_knowledge, task_ingest_brand_asset, task_generate_event_campaign
import uuid
import shutil
import os
from datetime import datetime

router = APIRouter()

UPLOAD_DIR = "./uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

@router.post("/events/")
def create_event(title: str, description: str, date: str, target_audience: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    event_id = str(uuid.uuid4())
    event = BusinessEvent(
        id=event_id,
        title=title,
        description=description,
        date=date,
        target_audience=target_audience,
        created_by=current_user.id
    )
    db.add(event)
    
    campaign_id = str(uuid.uuid4())
    campaign = Campaign(
        id=campaign_id,
        source="event",
        event_id=event_id,
        status=CampaignStatus.DRAFT.value,
        created_by=current_user.id
    )
    db.add(campaign)
    db.commit()
    
    # Trigger background AI task
    task_generate_event_campaign.delay(campaign_id)
    return {"message": "Event created and campaign generation started", "campaign_id": campaign_id}

@router.get("/campaigns/")
def get_campaigns(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return db.query(Campaign).order_by(Campaign.created_at.desc()).all()

@router.get("/campaigns/{campaign_id}")
def get_campaign(campaign_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    return campaign

@router.put("/campaigns/{campaign_id}/approve")
def approve_campaign(campaign_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    
    campaign.status = CampaignStatus.APPROVED.value
    db.commit()
    return {"message": "Campaign approved for scheduling"}

@router.post("/upload/knowledge")
def upload_knowledge(file: UploadFile = File(...), db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    file_id = str(uuid.uuid4())
    filepath = f"{UPLOAD_DIR}/{file_id}_{file.filename}"
    with open(filepath, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    doc = KnowledgeDocument(id=file_id, filename=file.filename, filepath=filepath, uploaded_by=current_user.id)
    db.add(doc)
    db.commit()
    
    task_ingest_knowledge.delay(filepath)
    return {"message": "Knowledge document uploaded and queued for ingestion"}

@router.post("/upload/asset")
def upload_asset(file: UploadFile = File(...), db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    file_id = str(uuid.uuid4())
    filepath = f"{UPLOAD_DIR}/{file_id}_{file.filename}"
    with open(filepath, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    asset = BrandAsset(id=file_id, filename=file.filename, filepath=filepath, uploaded_by=current_user.id)
    db.add(asset)
    db.commit()
    
    task_ingest_brand_asset.delay(filepath)
    return {"message": "Brand asset uploaded and queued for style ingestion"}

@router.get("/accounts/")
def get_accounts(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return db.query(ConnectedAccount).all()
