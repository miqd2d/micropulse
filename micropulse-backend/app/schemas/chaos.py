from pydantic import BaseModel
from datetime import datetime
from typing import Optional, Any


class ChaosExecute(BaseModel):
    chaos_type: str
    config: dict[str, Any]
    duration_seconds: int = 30


class ChaosOut(BaseModel):
    id: str
    service_id: str
    initiated_by: str
    chaos_type: str
    status: str
    config: Optional[dict]
    started_at: datetime
    completed_at: Optional[datetime]
    duration_seconds: Optional[int]
    result_summary: Optional[str]

    class Config:
        from_attributes = True


class ChaosComplete(BaseModel):
    event_id: str
    status: str
    result_summary: Optional[str] = None
