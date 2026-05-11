from pydantic import BaseModel
from datetime import datetime
from typing import Optional, Any


class HeartbeatIn(BaseModel):
    cpu_percent: Optional[float] = None
    memory_percent: Optional[float] = None
    memory_used_mb: Optional[float] = None
    uptime_seconds: Optional[float] = None
    status: str = "healthy"
    hostname: Optional[str] = None
    ip_address: Optional[str] = None
    response_time_ms: Optional[float] = None
    custom_metadata: Optional[dict[str, Any]] = None


class HeartbeatOut(BaseModel):
    id: str
    service_id: str
    timestamp: datetime
    status: str
    cpu_percent: Optional[float]
    memory_percent: Optional[float]
    memory_used_mb: Optional[float]
    response_time_ms: Optional[float]
    uptime_seconds: Optional[float]
    hostname: Optional[str]
    ip_address: Optional[str]
    custom_metadata: Optional[dict]

    class Config:
        from_attributes = True
