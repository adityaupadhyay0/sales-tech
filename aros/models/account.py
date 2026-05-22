import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Numeric, JSON, DateTime
from sqlalchemy.dialects.postgresql import UUID
from aros.database import Base

class Account(Base):
    __tablename__ = "accounts"
    
    # Use string representations for SQLite local test compatibility, but typed to preserve PG capabilities
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(255), nullable=False)
    domain = Column(String(255), unique=True, nullable=False, index=True)
    industry = Column(String(100), nullable=True)
    size_range = Column(String(50), nullable=True)
    annual_recurring_revenue = Column(Numeric(15, 2), default=0.00)
    health_score = Column(Integer, default=100)
    engagement_score = Column(Integer, default=0)
    buying_readiness = Column(String(50), default="COLD")  # COLD, WARM, HOT
    product_usage_profile = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
