# MicroPulse — Black Friday Chaos Engineering Demo
## Complete Setup & Presentation Guide

---

## 🎬 The Scenario

**Black Friday Sale** — Your e-commerce platform is handling peak traffic:
- **API Gateway** routing 2,800+ requests/second
- **Checkout Service** processing 100+ sessions/second  
- **Payment Service** handling real-time card transactions
- **Inventory Service** managing 12,847 SKUs in real-time

You will use MicroPulse to trigger chaos attacks and observe the cascading failures live on the dashboard.

---

## 📋 Pre-Demo Setup

### Step 1: Start Infrastructure + MicroPulse

```bash
cd micropulse-demo-services

# Start everything except demo services first
docker compose up backend postgres redis frontend --build
```

Wait until you see:
```
[Startup] Database tables verified ✓
[Startup] Redis heartbeat subscriber started ✓
[Startup] Health poller started ✓
```

### Step 2: Register Your 4 Services in MicroPulse

1. Open **http://localhost:5173** in your browser
2. Register an account (or log in)
3. Go to **Dashboard → Add Service** and register these 4 services:
   - `Payment Service`
   - `Checkout Service`  
   - `Inventory Service`
   - `API Gateway`
4. For each service, **copy the API key** shown in the dashboard

### Step 3: Set API Keys

Edit `micropulse-demo-services/.env`:

```env
PAYMENT_API_KEY=mp_live_xxxxxxxxxxxx    # ← paste from dashboard
CHECKOUT_API_KEY=mp_live_xxxxxxxxxxxx   # ← paste from dashboard
INVENTORY_API_KEY=mp_live_xxxxxxxxxxxx  # ← paste from dashboard
GATEWAY_API_KEY=mp_live_xxxxxxxxxxxx    # ← paste from dashboard
```

### Step 4: Start Demo Services

```bash
docker compose up payment-service checkout-service inventory-service api-gateway --build
```

Within 15 seconds all 4 services will appear as **healthy** (green) in the dashboard.

---

## 🎯 Chaos Attack Scenarios (Presentation Guide)

### ATTACK 1 — 🔥 CPU Stress: "Black Friday Traffic Spike"

**Story**: "It's midnight on Black Friday. Traffic has spiked 10x. The Payment Service CPU is at 100%."

In MicroPulse Dashboard:
1. Select **Payment Service**
2. Click **Chaos → CPU/Memory Stress**
3. Set: `cpu_workers=4`, `memory_mb=256`, `duration_seconds=60`
4. Click **Execute**

**What you see**: 
- Payment Service CPU graph shoots to 100%
- Response time rises from ~85ms to 3,000ms+
- `queue_backlog` metadata shows accumulating transactions
- Alert fires: "Chaos attack 'cpu_memory_stress' started"

**Live impact**: "847 payment transactions are stuck in queue. That's ~$127,000 stalled."

---

### ATTACK 2 — 🌐 Network Latency: "Payment Gateway Slow"

**Story**: "The payment gateway API is experiencing network congestion. Every checkout is timing out."

In MicroPulse Dashboard:
1. Select **Payment Service** (or Checkout Service)
2. Click **Chaos → Network Latency**
3. Set: `latency_ms=2000`, `jitter_ms=500`, `duration_seconds=60`
4. Click **Execute**

**What you see**:
- Response time jumps to 2,000ms+
- `checkout_timeouts` counter climbs in real-time
- `payment_gateway_latency_ms` visible in service metadata

**Live impact**: "Customers are hitting 'Payment Failed' errors. Carts are being abandoned."

> **Technical note**: Inside the Docker container, this uses Linux `tc` (traffic control) to inject **real** network latency at the kernel level — not just a software simulation.

---

### ATTACK 3 — 🚫 Dependency Failure: "Stripe API Down"

**Story**: "The payment processor (Stripe) is unreachable. All new payments are failing."

In MicroPulse Dashboard:
1. Select **Payment Service**
2. Click **Chaos → Dependency Failure**
3. Set: `block_hosts=["stripe.com", "payment-gateway.internal"]`, `duration_seconds=60`
4. Click **Execute**

**What you see**:
- `payment_processor_status` changes to `DOWN`
- `failed_transactions` counter climbing
- Response time shows 30,000ms (timeout)
- Alert fires when chaos completes

**Live impact**: "43 transactions failed per minute. $43,000 in lost sales over just 60 seconds."

---

### ATTACK 4 — 💀 Pod Kill: "Kubernetes Evicts the Payment Pod"

**Story**: "Under memory pressure, Kubernetes has killed the Payment Service pod. All in-flight transactions are gone."

In MicroPulse Dashboard:
1. Select **Payment Service**
2. Click **Chaos → Pod Kill**
3. Set: `signal=SIGTERM`, `delay_seconds=3`
4. Click **Execute**

**What you see**:
- Service goes from 🟢 Healthy → ⚠️ Warning → 🔴 Dead
- Dashboard shows "Last seen: X seconds ago"
- Alert fires: "Service offline"
- Container exits (Docker will restart it via `restart: unless-stopped`)
- After ~30 seconds, service comes back online automatically

**Live impact**: "847 pending payment transactions dropped. Customers double-charged risk. K8s restarts the pod in ~3 min."

---

## 🏗️ Architecture Diagram

```
┌─────────────────────────────────────────────────────┐
│                   MicroPulse Dashboard                │
│              http://localhost:5173                    │
└────────────────────┬────────────────────────────────┘
                     │ WebSocket (real-time)
┌────────────────────▼────────────────────────────────┐
│              MicroPulse Backend (FastAPI)            │
│              http://localhost:8000                   │
│                                                      │
│  ┌──────────┐  ┌──────────┐  ┌────────────────────┐ │
│  │ Postgres │  │  Redis   │  │  Socket.IO Manager │ │
│  └──────────┘  └──────────┘  └────────────────────┘ │
└──────────────────────┬──────────────────────────────┘
                       │ HTTP (heartbeat + chaos polling)
          ┌────────────┼────────────────────┐
          ▼            ▼                    ▼
  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌──────────────┐
  │   Payment    │ │   Checkout   │ │  Inventory   │ │ API Gateway  │
  │   Service    │ │   Service    │ │   Service    │ │              │
  │ (Docker)     │ │  (Docker)    │ │  (Docker)    │ │  (Docker)    │
  │              │ │              │ │              │ │              │
  │ SDK embedded │ │ SDK embedded │ │ SDK embedded │ │ SDK embedded │
  └──────────────┘ └──────────────┘ └──────────────┘ └──────────────┘
```

---

## 🔧 How the SDK Import Works (Fixed)

The key fix: instead of importing the SDK as a separate Python package (which caused import errors), **the SDK code is embedded directly inside each service file**. This is exactly how you'd use the "Generated SDK" from the dashboard in production — you copy the SDK class into your service.

Each service file contains the full `MicroPulseSDK` class, pre-configured to read API keys from environment variables (`MICROPULSE_API_KEY`).

### SDK Flow:
```
1. Service starts → SDK.start() → begins heartbeat + chaos polling threads
2. Every 15s: sends heartbeat to /api/heartbeat with CPU/RAM/metadata
3. Every 5s:  polls /api/chaos/pending?api_key=... 
4. When attack received: executes real chaos (tc, os.kill, socket patch)
5. Reports progress every 5s via /api/chaos/progress
6. When done: calls /api/chaos/complete
7. Dashboard updates in real-time via WebSocket
```

---

## ⚡ Quick Commands

```bash
# Start full stack
docker compose up --build

# Watch service logs
docker compose logs -f payment-service
docker compose logs -f checkout-service

# Restart a specific service after pod kill
docker compose restart payment-service

# Stop everything
docker compose down

# Reset (clean DB too)
docker compose down -v
```

---

## 🐛 Troubleshooting

| Problem | Fix |
|---------|-----|
| Services show "offline" | Check API keys in `.env` match dashboard |
| `tc` command fails | Ensure `cap_add: NET_ADMIN` in docker-compose.yml (already set) |
| Backend fails to start | Wait for postgres healthcheck: `docker compose logs postgres` |
| Port 8000 in use | Change port mapping in docker-compose.yml |
| Services restart immediately | Check logs: `docker compose logs payment-service` |
