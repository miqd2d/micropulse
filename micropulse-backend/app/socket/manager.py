import socketio
import json
from app.core.security import decode_access_token
from app.database import AsyncSessionLocal
from sqlalchemy import select

sio = socketio.AsyncServer(
    async_mode='asgi',
    cors_allowed_origins='*',
    logger=False,
    engineio_logger=False,
)

socket_app = socketio.ASGIApp(
    sio,
    socketio_path='socket.io',
)


# ──────────────────────────────────────────────
# Connection Events
# ──────────────────────────────────────────────

@sio.event
async def connect(sid, environ, auth):
    try:
        if not auth or 'token' not in auth:
            print(f"[Socket] Rejected {sid}: no auth token")
            return False

        token = auth['token']
        if token.startswith('Bearer '):
            token = token[7:]

        payload = decode_access_token(token)
        if not payload:
            print(f"[Socket] Rejected {sid}: invalid token")
            return False

        user_id = payload.get('sub')
        if not user_id:
            print(f"[Socket] Rejected {sid}: no sub in token")
            return False

        await sio.save_session(sid, {'user_id': user_id})
        await sio.enter_room(sid, f'user:{user_id}')

        print(f"[Socket] Connected: {sid} → user:{user_id}")
        return True

    except Exception as e:
        print(f"[Socket] Connection error for {sid}: {e}")
        return False


@sio.event
async def disconnect(sid):
    print(f"[Socket] Disconnected: {sid}")


@sio.event
async def subscribe_service(sid, data):
    try:
        session    = await sio.get_session(sid)
        user_id    = session.get('user_id')
        service_id = data.get('service_id')

        if not service_id or not user_id:
            return

        async with AsyncSessionLocal() as db:
            from app.models.service import Service
            result = await db.execute(
                select(Service).where(
                    Service.id == service_id,
                    Service.user_id == user_id,
                )
            )
            service = result.scalar_one_or_none()
            if not service:
                return

        await sio.enter_room(sid, f'service:{service_id}')
        print(f"[Socket] {sid} subscribed to service:{service_id}")

    except Exception as e:
        print(f"[Socket] subscribe_service error: {e}")


@sio.event
async def unsubscribe_service(sid, data):
    service_id = data.get('service_id')
    if service_id:
        await sio.leave_room(sid, f'service:{service_id}')
        print(f"[Socket] {sid} unsubscribed from service:{service_id}")


# ──────────────────────────────────────────────
# Redis Heartbeat Subscriber (Background Task)
# ──────────────────────────────────────────────

async def start_redis_heartbeat_subscriber():
    """
    Subscribes to Redis pub/sub channel pattern 'heartbeat:*'.
    When a heartbeat is published, emits 'heartbeat_update' to
    the matching user's socket room in real time.

    Started on app startup via asyncio.create_task().
    """
    import asyncio
    from app.redis_client import get_redis_raw

    print("[Socket] Starting Redis heartbeat subscriber...")

    while True:
        try:
            redis = await get_redis_raw()
            pubsub = redis.pubsub()
            await pubsub.psubscribe("heartbeat:*")   # ← pattern subscribe

            print("[Socket] Redis subscriber ready, listening on heartbeat:*")

            async for message in pubsub.listen():
                if message["type"] not in ("pmessage", "message"):
                    continue

                try:
                    # Channel is b"heartbeat:{user_id}"
                    channel = message.get("channel", b"").decode("utf-8")
                    user_id = channel.split(":")[-1]

                    data = message.get("data", b"")
                    if isinstance(data, bytes):
                        data = data.decode("utf-8")

                    payload = json.loads(data)

                    # Emit to user's room so all their dashboard tabs update
                    await sio.emit(
                        "heartbeat_update",
                        payload,
                        room=f"user:{user_id}",
                    )

                except Exception as inner_err:
                    print(f"[Socket] Error processing heartbeat message: {inner_err}")

        except Exception as e:
            print(f"[Socket] Redis subscriber crashed: {e}. Reconnecting in 3s...")
            import asyncio
            await asyncio.sleep(3)   # ← auto-reconnect on Redis disconnect
