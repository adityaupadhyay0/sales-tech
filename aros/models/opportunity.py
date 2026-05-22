import uuid
from datetime import datetime
from sqlalchemy import Column, String, ForeignKey, Numeric, Float, Integer, JSON, DateTime
from aros.database import Base

class Opportunity(Base):
    __tablename__ = "opportunities"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    account_id = Column(String(36), ForeignKey("accounts.id"), nullable=False)
    name = Column(String(255), nullable=False)
    stage = Column(String(100), default="PROSPECT")  # PROSPECT, QUALIFIED, MEETING_BOOKED, PROPOSAL, WON, LOST
    value = Column(Numeric(15, 2), default=0.00)
    win_probability = Column(Float, default=0.0)
    momentum_score = Column(Integer, default=50)
    risk_vectors = Column(JSON, default=list)
    forecast_confidence = Column(String(50), default="LOW")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
