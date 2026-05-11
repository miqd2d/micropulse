from pydantic import BaseModel
from datetime import datetime
from typing import Optional


class ServiceCreate(BaseModel):
    name: str
    description: Optional[str] = None
    service_type: str = "python"
    environment: str = "development"
    cpu_threshold: float = 80.0
    memory_threshold: float = 80.0
    response_time_threshold: float = 2000.0
    alert_email: Optional[str] = None
    alert_slack_webhook: Optional[str] = None


class ServiceUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    environment: Optional[str] = None
    cpu_threshold: Optional[float] = None
    memory_threshold: Optional[float] = None
    response_time_threshold: Optional[float] = None
    alert_email: Optional[str] = None
    alert_slack_webhook: Optional[str] = None


class ServiceOut(BaseModel):
    id: str
    name: str
    description: Optional[str]
    service_type: str
    environment: str
    is_active: bool
    cpu_threshold: float
    memory_threshold: float
    response_time_threshold: float
    alert_email: Optional[str]
    alert_slack_webhook: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class ServiceWithKey(ServiceOut):
    api_key: str
