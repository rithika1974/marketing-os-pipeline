from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy import Column, String, DateTime, Boolean, ForeignKey, Integer, Text, JSON
from app.models.enums import CampaignStatus
from sqlalchemy.orm import relationship
import datetime

SQLALCHEMY_DATABASE_URL = "sqlite:///./mcos_db.sqlite"

engine = create_engine(SQLALCHEMY_DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    is_admin = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    
class KnowledgeDocument(Base):
    __tablename__ = "knowledge_documents"

    id = Column(String, primary_key=True, index=True)
    filename = Column(String, nullable=False)
    filepath = Column(String, nullable=False)
    uploaded_by = Column(String, ForeignKey("users.id"))
    status = Column(String, default="pending") # pending, ingested, failed
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

class BrandAsset(Base):
    __tablename__ = "brand_assets"

    id = Column(String, primary_key=True, index=True)
    filename = Column(String, nullable=False)
    filepath = Column(String, nullable=False)
    uploaded_by = Column(String, ForeignKey("users.id"))
    status = Column(String, default="pending") # pending, analysed, failed
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

class BusinessEvent(Base):
    __tablename__ = "business_events"

    id = Column(String, primary_key=True, index=True)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    date = Column(String, nullable=False)
    target_audience = Column(String, nullable=False)
    created_by = Column(String, ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

class Campaign(Base):
    __tablename__ = "campaigns"

    id = Column(String, primary_key=True, index=True)
    source = Column(String, nullable=False) # 'automatic' or 'event'
    event_id = Column(String, ForeignKey("business_events.id"), nullable=True)
    status = Column(String, default=CampaignStatus.DRAFT.value) # generating, pending_review, approved, rejected, published
    
    # Store the entire assembled CampaignPackage JSON here
    package_data = Column(JSON, nullable=True)
    
    created_by = Column(String, ForeignKey("users.id"), nullable=True) # None if automatic
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

class ConnectedAccount(Base):
    __tablename__ = "connected_accounts"

    id = Column(String, primary_key=True, index=True)
    platform = Column(String, nullable=False) # 'linkedin', 'x_twitter'
    account_name = Column(String, nullable=False)
    access_token = Column(String, nullable=False)
    refresh_token = Column(String, nullable=True)
    expires_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
