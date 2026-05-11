import uuid
import enum
from datetime import datetime, timezone
from sqlalchemy import String, DateTime, Float, JSON, ForeignKey, Text, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class HeartbeatStatus(str, enum.Enum):
    HEALTHY   = "healthy"
    DEGRADED  = "degraded"
    UNHEALTHY = "unhealthy"


class Heartbeat(Base):
    __tablename__ = "heartbeats"
    __table_args__ = (Index("ix_heartbeats_service_timestamp", "service_id", "timestamp"),)

    id:               Mapped[str]   = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    service_id:       Mapped[str]   = mapped_column(String, ForeignKey("services.id", ondelete="CASCADE"), nullable=False)
    timestamp:        Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)
    status:           Mapped[str]   = mapped_column(Text, default="healthy")
    cpu_percent:      Mapped[float] = mapped_column(Float, nullable=True)
    memory_percent:   Mapped[float] = mapped_column(Float, nullable=True)
    memory_used_mb:   Mapped[float] = mapped_column(Float, nullable=True)
    response_time_ms: Mapped[float] = mapped_column(Float, nullable=True)
    uptime_seconds:   Mapped[float] = mapped_column(Float, nullable=True)
    hostname:         Mapped[str]   = mapped_column(String, nullable=True)
    ip_address:       Mapped[str]   = mapped_column(String, nullable=True)
    custom_metadata:  Mapped[dict]  = mapped_column(JSON, nullable=True)

    service: Mapped["Service"] = relationship("Service", back_populates="heartbeats")
