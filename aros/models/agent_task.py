import uuid
from datetime import datetime
from sqlalchemy import Column, String, Boolean, JSON, DateTime
from aros.database import Base

class AgentTask(Base):
    __tablename__ = "agent_tasks"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    agent_type = Column(String(100), nullable=False)  # e.g., RESEARCH, QUALIFICATION, OUTREACH
    status = Column(String(50), default="PENDING")  # PENDING, IN_PROGRESS, AWAITING_APPROVAL, COMPLETED, FAILED
    input_data = Column(JSON, nullable=False)
    output_data = Column(JSON, nullable=True)
    decision_trace = Column(JSON, nullable=False)  # Deep LLM reasoning audit chain
    approval_required = Column(Boolean, default=True)
    approved_by = Column(String(100), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
