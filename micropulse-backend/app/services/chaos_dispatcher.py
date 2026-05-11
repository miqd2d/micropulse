import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.redis_client import publish_chaos_command, clear_chaos_command
from app.models.chaos_event import ChaosEvent, ChaosStatus
from app.models.alert import Alert, AlertType
from app.models.service import Service


async def dispatch_chaos(
    service_id: str,
    user_id: str,
    chaos_type: str,
    config: dict,
    duration_seconds: int,
    db: AsyncSession,
) -> ChaosEvent:
    now      = datetime.now(timezone.utc)
    event_id = str(uuid.uuid4())

    # ── 1. Fetch service (needed for alert email) ─────────────
    svc_result = await db.execute(select(Service).where(Service.id == service_id))
    service    = svc_result.scalar_one_or_none()

    # ── 2. Create chaos event record ─────────────────────────
    chaos_event = ChaosEvent(
        id               = event_id,
        service_id       = service_id,
        initiated_by     = user_id,
        chaos_type       = chaos_type,
        status           = ChaosStatus.pending,
        config           = config,
        duration_seconds = duration_seconds,
        started_at       = now,
        completed_at     = None,
        result_summary   = None,
    )
    db.add(chaos_event)

    # ── 3. Create alert ───────────────────────────────────────
    alert_message = f"Chaos attack '{chaos_type}' started (duration: {duration_seconds}s)"
    alert = Alert(
        id          = str(uuid.uuid4()),
        service_id  = service_id,
        alert_type  = AlertType.CHAOS_STARTED,
        message     = alert_message,
        is_resolved = False,
        created_at  = now,
    )
    db.add(alert)
    await db.commit()
    await db.refresh(chaos_event)

    # ── 4. Send email notification (non-blocking) ─────────────
    if service and service.alert_email:
        try:
            from app.services.alert_engine import send_email_alert
            await send_email_alert(
                to_email     = service.alert_email,
                subject      = f"⚡ MicroPulse Chaos Started: {service.name}",
                service_name = service.name,
                alert_type   = "chaos_started",
                message      = alert_message,
                timestamp    = now,
            )
        except Exception as e:
            print(f"[ChaosDispatcher] Email error (chaos still dispatched): {e}")

    # ── 5. Publish to Redis ───────────────────────────────────
    command_payload = {
        "event_id":         event_id,
        "chaos_type":       chaos_type,
        "config":           config,
        "duration_seconds": duration_seconds,
        "issued_at":        now.isoformat(),
    }
    await publish_chaos_command(service_id, command_payload)

    # ── 6. Emit socket event ──────────────────────────────────
    try:
        from app.socket.manager import sio
        await sio.emit(
            "chaos_started",
            {
                "service_id":       service_id,
                "event_id":         event_id,
                "chaos_type":       chaos_type,
                "duration_seconds": duration_seconds,
                "issued_at":        now.isoformat(),
            },
            room=f"service:{service_id}",
        )
    except Exception as e:
        print(f"[ChaosDispatcher] Socket emit error: {e}")

    return chaos_event


async def cancel_chaos(
    service_id: str,
    event_id: str,
    db: AsyncSession,
) -> ChaosEvent:
    """
    1. Update chaos_event status to 'cancelled'
    2. Clear the pending Redis key
    3. Publish a cancel command
    4. Emit socket event
    """
    now = datetime.now(timezone.utc)

    result = await db.execute(
        select(ChaosEvent).where(ChaosEvent.id == event_id)
    )
    chaos_event = result.scalar_one_or_none()

    if chaos_event:
        chaos_event.status       = ChaosStatus.cancelled
        chaos_event.completed_at = now
        chaos_event.result_summary = "Cancelled by user"
        await db.commit()
        await db.refresh(chaos_event)

    # Clear pending key from Redis
    await clear_chaos_command(service_id)

    # Publish cancel signal for SDK
    await publish_chaos_command(service_id, {
        "event_id":   event_id,
        "chaos_type": "cancel",
        "issued_at":  now.isoformat(),
    })

    # Emit socket event
    try:
        from app.socket.manager import sio
        await sio.emit(
            "chaos_completed",
            {
                "service_id": service_id,
                "event_id":   event_id,
                "status":     "cancelled",
            },
            room=f"service:{service_id}",
        )
    except Exception as e:
        print(f"[ChaosDispatcher] Cancel socket error: {e}")

    return chaos_event
