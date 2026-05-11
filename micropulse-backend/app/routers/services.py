import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from datetime import datetime, timedelta, timezone
from app.database import get_db
from app.models.service import Service
from app.models.heartbeat import Heartbeat
from app.schemas.service import ServiceCreate, ServiceUpdate, ServiceOut, ServiceWithKey
from app.core.auth import get_current_active_user
from app.models.user import User

router = APIRouter(prefix="/services", tags=["services"])


@router.get("", response_model=list[ServiceOut])
async def list_services(db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    result = await db.execute(select(Service).where(Service.user_id == current_user.id))
    return result.scalars().all()


@router.post("", response_model=ServiceWithKey)
async def create_service(body: ServiceCreate, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    service = Service(**body.model_dump(), user_id=current_user.id)
    db.add(service)
    await db.commit()
    await db.refresh(service)
    return service


@router.get("/{service_id}", response_model=ServiceWithKey)
async def get_service(service_id: str, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    result = await db.execute(select(Service).where(Service.id == service_id, Service.user_id == current_user.id))
    service = result.scalar_one_or_none()
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")
    return service


@router.put("/{service_id}", response_model=ServiceOut)
async def update_service(service_id: str, body: ServiceUpdate, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    result = await db.execute(select(Service).where(Service.id == service_id, Service.user_id == current_user.id))
    service = result.scalar_one_or_none()
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(service, field, value)
    await db.commit()
    await db.refresh(service)
    return service


@router.delete("/{service_id}")
async def delete_service(service_id: str, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    result = await db.execute(select(Service).where(Service.id == service_id, Service.user_id == current_user.id))
    service = result.scalar_one_or_none()
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")
    await db.delete(service)
    await db.commit()
    return {"message": "Service deleted"}


@router.post("/{service_id}/regenerate-key", response_model=ServiceWithKey)
async def regenerate_key(service_id: str, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    result = await db.execute(select(Service).where(Service.id == service_id, Service.user_id == current_user.id))
    service = result.scalar_one_or_none()
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")
    service.api_key = str(uuid.uuid4())
    await db.commit()
    await db.refresh(service)
    return service


@router.get("/{service_id}/stats")
async def get_stats(service_id: str, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    result = await db.execute(select(Service).where(Service.id == service_id, Service.user_id == current_user.id))
    service = result.scalar_one_or_none()
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")

    now = datetime.now(timezone.utc)
    one_hour_ago = now - timedelta(hours=1)
    one_day_ago = now - timedelta(hours=24)

    hb_result = await db.execute(
        select(Heartbeat).where(Heartbeat.service_id == service_id).order_by(Heartbeat.timestamp.desc()).limit(100)
    )
    heartbeats = hb_result.scalars().all()

    day_hb = await db.execute(
        select(Heartbeat).where(Heartbeat.service_id == service_id, Heartbeat.timestamp >= one_day_ago)
    )
    day_beats = day_hb.scalars().all()
    healthy_count = sum(1 for h in day_beats if h.status == "healthy")
    uptime_pct = (healthy_count / len(day_beats) * 100) if day_beats else 0.0

    hour_hb = [h for h in heartbeats if h.timestamp >= one_hour_ago]
    avg_cpu = sum(h.cpu_percent for h in hour_hb if h.cpu_percent) / max(len(hour_hb), 1)
    avg_mem = sum(h.memory_percent for h in hour_hb if h.memory_percent) / max(len(hour_hb), 1)
    avg_rt = sum(h.response_time_ms for h in hour_hb if h.response_time_ms) / max(len(hour_hb), 1)
    total = await db.execute(select(func.count()).select_from(Heartbeat).where(Heartbeat.service_id == service_id))
    total_count = total.scalar()

    current_status = heartbeats[0].status if heartbeats else "unhealthy"

    return {
        "uptime_percent": round(uptime_pct, 2),
        "avg_cpu": round(avg_cpu, 2),
        "avg_memory": round(avg_mem, 2),
        "avg_response_time": round(avg_rt, 2),
        "total_heartbeats": total_count,
        "current_status": current_status,
        "heartbeats": [
            {
                "id": h.id,
                "timestamp": h.timestamp.isoformat(),
                "status": h.status,
                "cpu_percent": h.cpu_percent,
                "memory_percent": h.memory_percent,
                "memory_used_mb": h.memory_used_mb,
                "response_time_ms": h.response_time_ms,
                "uptime_seconds": h.uptime_seconds,
                "hostname": h.hostname,
                "ip_address": h.ip_address,
            }
            for h in reversed(heartbeats)
        ],
    }


@router.get("/{service_id}/heartbeats")
async def get_heartbeats(service_id: str, limit: int = 100, offset: int = 0, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    result = await db.execute(select(Service).where(Service.id == service_id, Service.user_id == current_user.id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Service not found")
    hb_result = await db.execute(
        select(Heartbeat).where(Heartbeat.service_id == service_id).order_by(Heartbeat.timestamp.desc()).limit(limit).offset(offset)
    )
    return hb_result.scalars().all()
