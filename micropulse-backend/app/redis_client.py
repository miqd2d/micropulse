import json
from typing import Optional
import redis.asyncio as aioredis
from app.config import settings

_redis: Optional[aioredis.Redis] = None


async def get_redis_raw() -> aioredis.Redis:
    global _redis
    if _redis is None:
        _redis = aioredis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=False,
        )
    return _redis


async def get_redis() -> aioredis.Redis:
    return await get_redis_raw()


# ── Last-seen ─────────────────────────────────────────────────

async def set_service_last_seen(service_id: str, timestamp: str) -> None:
    redis = await get_redis_raw()
    await redis.set(f"last_seen:{service_id}", timestamp, ex=120)


async def get_service_last_seen(service_id: str) -> Optional[str]:
    redis = await get_redis_raw()
    value = await redis.get(f"last_seen:{service_id}")
    if value is None:
        return None
    return value.decode("utf-8") if isinstance(value, bytes) else value


# ── Heartbeat pub/sub ─────────────────────────────────────────

async def publish_heartbeat(user_id: str, payload: dict) -> None:
    redis = await get_redis_raw()
    await redis.publish(f"heartbeat:{user_id}", json.dumps(payload))


# ── Chaos commands ────────────────────────────────────────────

async def publish_chaos_command(service_id: str, command_payload: dict) -> None:
    """Publish to pub/sub AND store as pending key for SDK HTTP polling."""
    redis = await get_redis_raw()
    await redis.publish(f"chaos:{service_id}", json.dumps(command_payload))
    await redis.set(f"chaos_pending:{service_id}", json.dumps(command_payload), ex=300)


async def get_pending_chaos_command(service_id: str) -> Optional[dict]:
    """Used by heartbeat.py and chaos.py to check for pending chaos."""
    redis = await get_redis_raw()
    value = await redis.get(f"chaos_pending:{service_id}")
    if value is None:
        return None
    raw = value.decode("utf-8") if isinstance(value, bytes) else value
    return json.loads(raw)


async def clear_pending_chaos(service_id: str) -> None:
    """Used by chaos.py after SDK picks up the command."""
    redis = await get_redis_raw()
    await redis.delete(f"chaos_pending:{service_id}")


# ── Alias so chaos_dispatcher.py import works ─────────────────
# chaos_dispatcher imports: publish_chaos_command, clear_chaos_command
clear_chaos_command = clear_pending_chaos   # ← alias, same function
