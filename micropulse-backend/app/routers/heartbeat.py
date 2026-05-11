import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Header, HTTPException, status, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.models.service import Service
from app.models.heartbeat import Heartbeat
from app.redis_client import (
    get_redis,
    set_service_last_seen,
    get_pending_chaos_command,   # ✅ correct name
    publish_heartbeat,
)

router = APIRouter(tags=["heartbeat"])


# ── Ping / health check ───────────────────────────────────────

@router.get("/heartbeat/ping")
async def ping():
    return {"status": "ok"}


# ── Main heartbeat ingestion ──────────────────────────────────

@router.post("/heartbeat")
async def receive_heartbeat(
    payload: dict,
    x_api_key: str = Header(..., alias="X-API-Key"),
    db: AsyncSession = Depends(get_db),
):
    """
    No JWT auth — authenticated by X-API-Key header.
    Called by the MicroPulse SDK every heartbeat_interval seconds.
    """

    # ── 1. Resolve service by API key ─────────────────────────
    result  = await db.execute(
        select(Service).where(Service.api_key == x_api_key)
    )
    service = result.scalar_one_or_none()

    if not service:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key",
        )

    if not service.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Service is inactive",
        )

    now = datetime.now(timezone.utc)

    # ── 2. Build and insert heartbeat record ──────────────────
    heartbeat = Heartbeat(
        id               = str(uuid.uuid4()),
        service_id       = service.id,
        timestamp        = now,
        status           = payload.get("status", "healthy"),
        cpu_percent      = payload.get("cpu_percent"),
        memory_percent   = payload.get("memory_percent"),
        memory_used_mb   = payload.get("memory_used_mb"),
        response_time_ms = payload.get("response_time_ms"),
        uptime_seconds   = payload.get("uptime_seconds"),
        hostname         = payload.get("hostname"),
        ip_address       = payload.get("ip_address"),
        custom_metadata  = payload.get("custom_metadata"),
    )
    db.add(heartbeat)
    await db.commit()
    await db.refresh(heartbeat)

    # ── 3. Update Redis last-seen timestamp ───────────────────
    await set_service_last_seen(service.id, now.isoformat())

    # ── 4. Publish to Redis for live dashboard push ───────────
    await publish_heartbeat(
        user_id=service.user_id,
        payload={
            "service_id":      service.id,
            "service_name":    service.name,
            "timestamp":       now.isoformat(),
            "status":          heartbeat.status,
            "cpu_percent":     heartbeat.cpu_percent,
            "memory_percent":  heartbeat.memory_percent,
            "memory_used_mb":  heartbeat.memory_used_mb,
            "response_time_ms": heartbeat.response_time_ms,
            "uptime_seconds":  heartbeat.uptime_seconds,
            "hostname":        heartbeat.hostname,
        },
    )

    # ── 5. Check thresholds → create alerts if breached ───────
    try:
        from app.services.alert_engine import check_and_alert
        await check_and_alert(service, heartbeat, db, None)
    except Exception as e:
        print(f"[Heartbeat] Alert engine error: {e}")

    # ── 6. Check for pending chaos commands ───────────────────
    chaos_command = await get_pending_chaos_command(service.id)   # ✅
    chaos_pending = chaos_command is not None

    return {
        "received":      True,
        "timestamp":     now.isoformat(),
        "chaos_pending": chaos_pending,
        # If chaos is pending, include the command so SDK can act immediately
        **({"chaos_command": chaos_command} if chaos_pending else {}),
    }
