import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status, Header
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

from app.database import get_db
from app.core.auth import get_current_active_user
from app.models.user import User
from app.models.service import Service
from app.models.chaos_event import ChaosEvent, ChaosStatus
from app.models.alert import Alert, AlertType
from app.redis_client import (
    get_pending_chaos_command,
    clear_pending_chaos,
    publish_chaos_command,
)
from app.services.chaos_dispatcher import dispatch_chaos, cancel_chaos

router = APIRouter(tags=["chaos"])


# ── SDK Routes (NO JWT — must be defined BEFORE /{service_id} routes) ────────

@router.get("/chaos/pending")
async def get_pending_chaos(
    api_key: str,
    db: AsyncSession = Depends(get_db),
):
    """SDK polls this every chaos_poll_interval seconds."""
    result  = await db.execute(select(Service).where(Service.api_key == api_key))
    service = result.scalar_one_or_none()
    if not service:
        raise HTTPException(status_code=401, detail="Invalid API key")

    command = await get_pending_chaos_command(service.id)
    if not command:
        return {"command": None}

    # Mark event as running in DB AND clear pending key so SDK doesn't re-execute
    if "event_id" in command:
        event_result = await db.execute(
            select(ChaosEvent).where(ChaosEvent.id == command["event_id"])
        )
        event = event_result.scalar_one_or_none()
        if event and event.status == ChaosStatus.pending:
            event.status = ChaosStatus.running
            await db.commit()

    # Clear the pending key immediately so the SDK won't re-pick it up on the next poll
    await clear_pending_chaos(service.id)

    return {"command": command}


@router.post("/chaos/complete")
async def complete_chaos(
    payload: dict,
    x_api_key: str   = Header(..., alias="X-API-Key"),
    db: AsyncSession = Depends(get_db),
):
    """SDK calls this when a chaos attack finishes."""
    result  = await db.execute(select(Service).where(Service.api_key == x_api_key))
    service = result.scalar_one_or_none()
    if not service:
        raise HTTPException(status_code=401, detail="Invalid API key")

    event_id       = payload.get("event_id")
    final_status   = payload.get("status", "completed")
    result_summary = payload.get("result_summary", "")
    now            = datetime.now(timezone.utc)

    event = None
    alert_message = ""
    if event_id:
        event_result = await db.execute(
            select(ChaosEvent).where(ChaosEvent.id == event_id)
        )
        event = event_result.scalar_one_or_none()
        if event:
            event.status         = final_status
            event.completed_at   = now
            event.result_summary = result_summary

        alert_message = f"Chaos attack '{event.chaos_type if event else '?'}' {final_status}. {result_summary}"
        alert = Alert(
            id          = str(uuid.uuid4()),
            service_id  = service.id,
            alert_type  = AlertType.CHAOS_COMPLETED,
            message     = alert_message,
            is_resolved = False,
            created_at  = now,
        )
        db.add(alert)
        await db.commit()

        # ── Send email notification for chaos completion ──────
        if service.alert_email and alert_message:
            try:
                from app.services.alert_engine import send_email_alert
                await send_email_alert(
                    to_email     = service.alert_email,
                    subject      = f"⚡ MicroPulse Chaos {final_status.title()}: {service.name}",
                    service_name = service.name,
                    alert_type   = "chaos_started",  # reuses purple colour
                    message      = alert_message,
                    timestamp    = now,
                )
            except Exception as e:
                print(f"[ChaosRouter] Email error (chaos already completed in DB): {e}")

    # Clear Redis pending key
    await clear_pending_chaos(service.id)

    # Emit socket event
    try:
        from app.socket.manager import sio
        await sio.emit(
            "chaos_completed",
            {
                "service_id":    service.id,
                "event_id":      event_id,
                "status":        final_status,
                "result_summary": result_summary,
            },
            room=f"service:{service.id}",
        )
    except Exception as e:
        print(f"[Chaos] Socket emit error: {e}")

    return {"received": True}


@router.post("/chaos/progress")
async def chaos_progress(
    payload: dict,
    x_api_key: str   = Header(..., alias="X-API-Key"),
    db: AsyncSession = Depends(get_db),
):
    """SDK calls this to push live progress updates."""
    result  = await db.execute(select(Service).where(Service.api_key == x_api_key))
    service = result.scalar_one_or_none()
    if not service:
        raise HTTPException(status_code=401, detail="Invalid API key")

    try:
        from app.socket.manager import sio
        await sio.emit(
            "chaos_progress",
            {"service_id": service.id, **payload},
            room=f"service:{service.id}",
        )
    except Exception as e:
        print(f"[Chaos] Progress socket error: {e}")

    return {"received": True}


# ── JWT-authenticated routes (AFTER static /chaos/xxx routes) ─────────────────

@router.post("/chaos/{service_id}/execute")
async def execute_chaos(
    service_id: str,
    payload: dict,
    db: AsyncSession       = Depends(get_db),
    current_user: User     = Depends(get_current_active_user),
):
    result  = await db.execute(
        select(Service).where(
            Service.id      == service_id,
            Service.user_id == current_user.id,
        )
    )
    service = result.scalar_one_or_none()
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")

    chaos_type       = payload.get("chaos_type")
    config           = payload.get("config", {})
    duration_seconds = payload.get("duration_seconds", 30)

    if chaos_type not in ("pod_kill", "network_latency", "cpu_memory_stress", "dependency_failure"):
        raise HTTPException(status_code=422, detail="Invalid chaos_type")

    chaos_event = await dispatch_chaos(
        service_id       = service_id,
        user_id          = current_user.id,
        chaos_type       = chaos_type,
        config           = config,
        duration_seconds = duration_seconds,
        db               = db,
    )

    return {
        "id":               chaos_event.id,
        "service_id":       chaos_event.service_id,
        "chaos_type":       chaos_event.chaos_type,
        "status":           chaos_event.status,
        "duration_seconds": chaos_event.duration_seconds,
        "started_at":       chaos_event.started_at.isoformat(),
    }


@router.post("/chaos/{service_id}/cancel")
async def cancel_chaos_route(
    service_id: str,
    payload: dict,
    db: AsyncSession   = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result  = await db.execute(
        select(Service).where(
            Service.id      == service_id,
            Service.user_id == current_user.id,
        )
    )
    service = result.scalar_one_or_none()
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")

    event_id = payload.get("event_id")
    if not event_id:
        raise HTTPException(status_code=422, detail="event_id is required")

    await cancel_chaos(service_id, event_id, db)
    return {"status": "cancelled", "event_id": event_id}


@router.get("/chaos/{service_id}/history")
async def get_chaos_history(
    service_id: str,
    db: AsyncSession   = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result  = await db.execute(
        select(Service).where(
            Service.id      == service_id,
            Service.user_id == current_user.id,
        )
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Service not found")

    events_result = await db.execute(
        select(ChaosEvent)
        .where(ChaosEvent.service_id == service_id)
        .order_by(desc(ChaosEvent.started_at))
        .limit(20)
    )
    events = events_result.scalars().all()

    return [
        {
            "id":             e.id,
            "chaos_type":     e.chaos_type,
            "status":         e.status,
            "started_at":     e.started_at.isoformat() if e.started_at else None,
            "completed_at":   e.completed_at.isoformat() if e.completed_at else None,
            "duration_seconds": e.duration_seconds,
            "result_summary": e.result_summary,
        }
        for e in events
    ]


@router.get("/chaos/{service_id}/active")
async def get_active_chaos(
    service_id: str,
    db: AsyncSession   = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result  = await db.execute(
        select(Service).where(
            Service.id      == service_id,
            Service.user_id == current_user.id,
        )
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Service not found")

    active_result = await db.execute(
        select(ChaosEvent).where(
            ChaosEvent.service_id == service_id,
            ChaosEvent.status.in_([ChaosStatus.pending, ChaosStatus.running]),
        )
    )
    event = active_result.scalar_one_or_none()
    if not event:
        return {"active": False, "event": None}

    return {
        "active": True,
        "event": {
            "id":               event.id,
            "chaos_type":       event.chaos_type,
            "status":           event.status,
            "started_at":       event.started_at.isoformat() if event.started_at else None,
            "duration_seconds": event.duration_seconds,
        },
    }
