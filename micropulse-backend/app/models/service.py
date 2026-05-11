import uuid
import enum
from datetime import datetime, timezone
from sqlalchemy import String, Boolean, DateTime, Float, Text, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class ServiceType(str, enum.Enum):
    PYTHON = "python"
    NODEJS = "nodejs"
    DOCKER = "docker"
    OTHER  = "other"


class ServiceEnvironment(str, enum.Enum):
    DEVELOPMENT = "development"
    STAGING     = "staging"
    PRODUCTION  = "production"


class Service(Base):
    __tablename__ = "services"

    id:                       Mapped[str]   = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id:                  Mapped[str]   = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name:                     Mapped[str]   = mapped_column(String, nullable=False)
    description:              Mapped[str]   = mapped_column(Text, nullable=True)
    service_type:             Mapped[str]   = mapped_column(String, default=ServiceType.PYTHON)
    api_key:                  Mapped[str]   = mapped_column(String, unique=True, index=True, default=lambda: str(uuid.uuid4()))
    environment:              Mapped[str]   = mapped_column(String, default=ServiceEnvironment.DEVELOPMENT)
    is_active:                Mapped[bool]  = mapped_column(Boolean, default=True)
    alert_email:              Mapped[str]   = mapped_column(String, nullable=True)
    alert_slack_webhook:      Mapped[str]   = mapped_column(String, nullable=True)
    cpu_threshold:            Mapped[float] = mapped_column(Float, default=80.0)
    memory_threshold:         Mapped[float] = mapped_column(Float, default=80.0)
    response_time_threshold:  Mapped[float] = mapped_column(Float, default=2000.0)
    created_at:               Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at:               Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    last_seen:                Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)

    user:         Mapped["User"]            = relationship("User", back_populates="services")
    heartbeats:   Mapped[list["Heartbeat"]] = relationship("Heartbeat", back_populates="service", cascade="all, delete-orphan")
    alerts:       Mapped[list["Alert"]]     = relationship("Alert", back_populates="service", cascade="all, delete-orphan")
    chaos_events: Mapped[list["ChaosEvent"]]= relationship("ChaosEvent", back_populates="service", cascade="all, delete-orphan")
