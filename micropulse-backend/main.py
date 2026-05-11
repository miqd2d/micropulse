import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import engine, Base
from app.socket.manager import sio, socket_app, start_redis_heartbeat_subscriber
from app.services.health_poller import start_health_poller

# ── Routers ──────────────────────────────────────────────────
from app.routers import auth, services, heartbeat, alerts, sdk_download
from app.routers import chaos_router as chaos

import socketio


# ── Lifespan (startup / shutdown) ────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    # ✅ Create all tables on startup
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("[Startup] Database tables verified ✓")

    # ✅ Start Redis heartbeat subscriber as background task
    subscriber_task = asyncio.create_task(start_redis_heartbeat_subscriber())
    print("[Startup] Redis heartbeat subscriber started ✓")

    # ✅ Start health poller (dead service detector)
    poller_task = asyncio.create_task(start_health_poller())
    print("[Startup] Health poller started ✓")

    yield  # ← app runs here

    # ── Shutdown ─────────────────────────────────────────────
    subscriber_task.cancel()
    poller_task.cancel()
    try:
        await subscriber_task
    except asyncio.CancelledError:
        pass
    try:
        await poller_task
    except asyncio.CancelledError:
        pass
    print("[Shutdown] Background tasks stopped ✓")


# ── FastAPI App ───────────────────────────────────────────────
app = FastAPI(
    title="MicroPulse API",
    version="1.0.0",
    lifespan=lifespan,
)

# ── CORS ─────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL, "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ──────────────────────────────────────────────────
app.include_router(auth.router,         prefix="/api")
app.include_router(services.router,     prefix="/api")
app.include_router(heartbeat.router,    prefix="/api")
app.include_router(chaos.router,        prefix="/api")
app.include_router(alerts.router,       prefix="/api")
app.include_router(sdk_download.router, prefix="/api")


@app.get("/api/health")
async def health_check():
    return {"status": "ok", "service": "MicroPulse API"}


# ── Mount Socket.IO ───────────────────────────────────────────
# This MUST be last — it wraps the entire FastAPI app
combined_app = socketio.ASGIApp(
    sio,
    other_asgi_app=app,
    socketio_path="/ws/socket.io",
)
