import asyncio
import uuid
from datetime import datetime, timezone, timedelta

from sqlalchemy import select
from app.database import AsyncSessionLocal
from app.models.service import Service
from app.models.heartbeat import Heartbeat
from app.models.alert import Alert, AlertType
from app.redis_client import get_service_last_seen
from app.config import settings


# ──────────────────────────────────────────────────────────────
# Core polling logic — runs every HEALTH_POLL_INTERVAL_SECONDS
# ──────────────────────────────────────────────────────────────

async def _poll_once():
    """
    Check all active services.
    If a service hasn't sent a heartbeat within HEARTBEAT_TIMEOUT_SECONDS,
    mark it unhealthy, create an alert, and emit a socket event.
    """
    now = datetime.now(timezone.utc)

    async with AsyncSessionLocal() as db:
        # Fetch all active services
        result  = await db.execute(select(Service).where(Service.is_active == True))
        services = result.scalars().all()

        for service in services:
            try:
                last_seen_str = await get_service_last_seen(service.id)

                # ── Determine if service is timed out ────────────────
                if last_seen_str is None:
                    # Never seen — skip if service was just created (< timeout ago)
                    if service.created_at:
                        created = service.created_at
                        # Ensure timezone-aware comparison
                        if created.tzinfo is None:
                            created = created.replace(tzinfo=timezone.utc)
                        age_seconds = (now - created).total_seconds()
                        if age_seconds < settings.HEARTBEAT_TIMEOUT_SECONDS:
                            continue   # Too new, give it time to start
                    else:
                        continue
                    timed_out = True
                else:
                    # Parse last seen timestamp
                    try:
                        last_seen = datetime.fromisoformat(last_seen_str)
                        if last_seen.tzinfo is None:
                            last_seen = last_seen.replace(tzinfo=timezone.utc)
                        elapsed   = (now - last_seen).total_seconds()
                        timed_out = elapsed > settings.HEARTBEAT_TIMEOUT_SECONDS
                    except (ValueError, TypeError):
                        timed_out = True

                if not timed_out:
                    continue

                # ── Check if we already have a recent "service_down" alert ──
                # Avoid spamming alerts every 30 seconds
                cutoff = now - timedelta(seconds=settings.HEARTBEAT_TIMEOUT_SECONDS * 2)
                existing_alert = await db.execute(
                    select(Alert).where(
                        Alert.service_id == service.id,
                        Alert.alert_type == AlertType.SERVICE_DOWN,
                        Alert.created_at  >= cutoff,
                        Alert.is_resolved == False,
                    )
                )
                if existing_alert.scalar_one_or_none():
                    continue   # Already alerted recently, skip

                # ── Insert unhealthy heartbeat ────────────────────────
                dead_heartbeat = Heartbeat(
                    id         = str(uuid.uuid4()),
                    service_id = service.id,
                    timestamp  = now,
                    status     = "unhealthy",
                    # All metrics null — service is unreachable
                    cpu_percent      = None,
                    memory_percent   = None,
                    memory_used_mb   = None,
                    response_time_ms = None,
                    uptime_seconds   = None,
                    hostname         = None,
                    ip_address       = None,
                    custom_metadata  = None,
                )
                db.add(dead_heartbeat)

                # ── Create service_down alert ─────────────────────────
                alert = Alert(
                    id          = str(uuid.uuid4()),
                    service_id  = service.id,
                    alert_type  = AlertType.SERVICE_DOWN,
                    message     = (
                        f"Service '{service.name}' has not sent a heartbeat "
                        f"in over {settings.HEARTBEAT_TIMEOUT_SECONDS} seconds."
                    ),
                    is_resolved = False,
                    created_at  = now,
                )
                db.add(alert)
                await db.commit()

                print(
                    f"[HealthPoller] ⚠️  Service '{service.name}' "
                    f"(id={service.id}) marked UNHEALTHY"
                )

                # ── Emit socket event ─────────────────────────────────
                try:
                    from app.socket.manager import sio
                    await sio.emit(
                        "service_down",
                        {
                            "service_id":   service.id,
                            "service_name": service.name,
                            "timestamp":    now.isoformat(),
                            "message":      alert.message,
                        },
                        room=f"user:{service.user_id}",
                    )
                except Exception as socket_err:
                    print(f"[HealthPoller] Socket emit error: {socket_err}")

                # ── Send email/Slack alerts if configured ─────────────
                try:
                    from app.services.alert_engine import (
                        send_email_alert,
                        send_slack_alert,
                    )
                    if service.alert_email:
                        await send_email_alert(
                            to_email     = service.alert_email,
                            subject      = f"🔴 MicroPulse: {service.name} is DOWN",
                            service_name = service.name,
                            alert_type   = "service_down",
                            message      = alert.message,
                            timestamp    = now,
                        )
                    if service.alert_slack_webhook:
                        await send_slack_alert(
                            webhook_url = service.alert_slack_webhook,
                            message     = f"🔴 *{service.name}* is DOWN — {alert.message}",
                        )
                except Exception as notify_err:
                    print(f"[HealthPoller] Notification error: {notify_err}")

            except Exception as service_err:
                print(
                    f"[HealthPoller] Error checking service "
                    f"'{service.name}': {service_err}"
                )


# ──────────────────────────────────────────────────────────────
# ✅ This is what main.py imports — infinite async loop
# ──────────────────────────────────────────────────────────────

async def start_health_poller():
    """
    Infinite async loop that runs _poll_once() every
    HEALTH_POLL_INTERVAL_SECONDS (default 30s).

    Started as an asyncio background task in main.py:
        asyncio.create_task(start_health_poller())
    """
    interval = getattr(settings, "HEALTH_POLL_INTERVAL_SECONDS", 30)
    print(f"[HealthPoller] Started — polling every {interval}s")

    # Wait one full interval before first poll
    # so the app has time to fully start up
    await asyncio.sleep(interval)

    while True:
        try:
            await _poll_once()
        except Exception as e:
            print(f"[HealthPoller] Unexpected error in poll cycle: {e}")
        finally:
            await asyncio.sleep(interval)
