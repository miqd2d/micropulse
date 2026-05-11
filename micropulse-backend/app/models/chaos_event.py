import uuid
import enum
from datetime import datetime, timezone
from sqlalchemy import String, DateTime, Integer, Text, JSON, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class ChaosType(str, enum.Enum):
    POD_KILL           = "pod_kill"
    NETWORK_LATENCY    = "network_latency"
    CPU_MEMORY_STRESS  = "cpu_memory_stress"
    DEPENDENCY_FAILURE = "dependency_failure"


class ChaosStatus(str, enum.Enum):
    pending   = "pending"
    running   = "running"
    completed = "completed"
    failed    = "failed"
    cancelled = "cancelled"


class ChaosEvent(Base):
    __tablename__ = "chaos_events"

    id:              Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    service_id:      Mapped[str] = mapped_column(String, ForeignKey("services.id", ondelete="CASCADE"), nullable=False, index=True)
    initiated_by:    Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    chaos_type:      Mapped[str] = mapped_column(String, nullable=False)
    status:          Mapped[str] = mapped_column(String, default=ChaosStatus.pending)
    config:          Mapped[dict] = mapped_column(JSON, nullable=True)
    started_at:      Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    completed_at:    Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_seconds: Mapped[int]    = mapped_column(Integer, nullable=True)
    result_summary:  Mapped[str]     = mapped_column(Text, nullable=True)

    service: Mapped["Service"] = relationship("Service", back_populates="chaos_events")
