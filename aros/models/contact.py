import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, ForeignKey, JSON, DateTime
from aros.database import Base

class Contact(Base):
    __tablename__ = "contacts"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    account_id = Column(String(36), ForeignKey("accounts.id"), nullable=False)
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    email = Column(String(255), unique=True, nullable=False, index=True)
    role = Column(String(150), nullable=True)
    influence_score = Column(Integer, default=50)
    responsiveness_profile = Column(JSON, default=dict)
    communication_preference = Column(String(50), default="EMAIL")
    sentiment_trend = Column(String(50), default="NEUTRAL")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
