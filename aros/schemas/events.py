import uuid
from datetime import datetime
from typing import Dict, Any, Optional
from pydantic import BaseModel, Field

class EventHeader(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    event_type: str
    source: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    schema_version: str = "1.0.0"

class RevenueEvent(BaseModel):
    header: EventHeader
    payload: Dict[str, Any]
