import uuid
from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime
from aros.database import Base

class AuditLog(Base):
    __tablename__ = "audit_logs"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    event_type = Column(String(100), nullable=False)  # e.g., action.approved, safety.breach
    actor = Column(String(150), nullable=False)  # e.g., system.engine, human.admin
    description = Column(Text, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow)
