import uuid
import enum
from datetime import datetime, timezone
from sqlalchemy import String, Boolean, DateTime, Text, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class AlertType(str, enum.Enum):
    SERVICE_DOWN       = "service_down"
    HIGH_CPU           = "high_cpu"
    HIGH_MEMORY        = "high_memory"
    HIGH_RESPONSE_TIME = "high_response_time"
    CHAOS_STARTED      = "chaos_started"
    CHAOS_COMPLETED    = "chaos_completed"


class Alert(Base):
    __tablename__ = "alerts"

    id:          Mapped[str]  = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    service_id:  Mapped[str]  = mapped_column(String, ForeignKey("services.id", ondelete="CASCADE"), nullable=False, index=True)
    alert_type:  Mapped[str]  = mapped_column(String, nullable=False)
    message:     Mapped[str]  = mapped_column(Text, nullable=False)
    is_resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at:  Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    resolved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)

    service: Mapped["Service"] = relationship("Service", back_populates="alerts")
