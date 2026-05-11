from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.core.auth import get_current_active_user
from app.models.user import User
from app.models.service import Service
from app.config import settings

router = APIRouter(tags=["sdk"])


def _generate_python_sdk(service_name: str, api_key: str, backend_url: str) -> str:
    return f'''"""
MicroPulse Python SDK
Auto-generated for service: {service_name}
API Key: {api_key}
Backend: {backend_url}
"""
import time, threading, requests, psutil, socket, os, signal
from datetime import datetime

API_KEY      = "{api_key}"
SERVICE_NAME = "{service_name}"
BACKEND_URL  = "{backend_url}"
HEARTBEAT_INTERVAL = 30
CHAOS_POLL_INTERVAL = 5


class MicroPulseSDK:
    def __init__(self, api_key=API_KEY, service_name=SERVICE_NAME,
                 backend_url=BACKEND_URL,
                 heartbeat_interval=HEARTBEAT_INTERVAL,
                 chaos_poll_interval=CHAOS_POLL_INTERVAL):
        self.api_key             = api_key
        self.service_name        = service_name
        self.backend_url         = backend_url
        self.heartbeat_interval  = heartbeat_interval
        self.chaos_poll_interval = chaos_poll_interval
        self._running            = False
        self._custom_metadata    = {{}}
        self._response_time_ms   = None
        self._start_time         = time.time()

    def set_custom_metadata(self, key, value):
        self._custom_metadata[key] = value

    def report_response_time(self, ms):
        self._response_time_ms = ms

    def _heartbeat_loop(self):
        while self._running:
            try:
                mem  = psutil.virtual_memory()
                payload = {{
                    "cpu_percent":      psutil.cpu_percent(interval=1),
                    "memory_percent":   mem.percent,
                    "memory_used_mb":   mem.used / 1024 / 1024,
                    "uptime_seconds":   time.time() - self._start_time,
                    "status":           "healthy",
                    "hostname":         socket.gethostname(),
                    "ip_address":       socket.gethostbyname(socket.gethostname()),
                    "response_time_ms": self._response_time_ms,
                    "custom_metadata":  self._custom_metadata,
                }}
                resp = requests.post(
                    f"{{self.backend_url}}/api/heartbeat",
                    json=payload,
                    headers={{"X-API-Key": self.api_key}},
                    timeout=10,
                )
                data = resp.json()
                print(f"[MicroPulse] Heartbeat sent — status: {{data.get('status', 'ok')}}")
                if data.get("chaos_pending"):
                    print("[MicroPulse] Chaos command pending!")
            except Exception as e:
                print(f"[MicroPulse] Heartbeat error: {{e}}")
            time.sleep(self.heartbeat_interval)

    def _chaos_loop(self):
        while self._running:
            try:
                resp = requests.get(
                    f"{{self.backend_url}}/api/chaos/pending",
                    params={{"api_key": self.api_key}},
                    timeout=10,
                )
                data    = resp.json()
                command = data.get("command")
                if command:
                    chaos_type = command.get("chaos_type")
                    config     = command.get("config", {{}})
                    if chaos_type == "pod_kill":
                        self._execute_pod_kill(config, command)
                    elif chaos_type == "cpu_memory_stress":
                        threading.Thread(target=self._execute_cpu_memory_stress,
                                         args=(config, command), daemon=True).start()
            except Exception as e:
                print(f"[MicroPulse] Chaos poll error: {{e}}")
            time.sleep(self.chaos_poll_interval)

    def _execute_pod_kill(self, config, command):
        sig = signal.SIGTERM if config.get("signal") == "SIGTERM" else signal.SIGKILL
        delay = config.get("delay_seconds", 0)
        print(f"[MicroPulse] POD KILL in {{delay}}s with {{sig}}")
        try:
            requests.post(f"{{self.backend_url}}/api/chaos/complete",
                          json={{"event_id": command.get("event_id"),
                                "status": "completed", "result_summary": "Process killed"}},
                          headers={{"X-API-Key": self.api_key}}, timeout=5)
        except: pass
        time.sleep(delay)
        os.kill(os.getpid(), sig)

    def _execute_cpu_memory_stress(self, config, command):
        import uuid as _uuid
        duration = config.get("duration_seconds", 30)
        workers  = config.get("cpu_workers", 2)
        mem_mb   = config.get("memory_mb", 128)
        stop_event = threading.Event()
        print(f"[MicroPulse] CPU/Memory stress: {{workers}} workers, {{mem_mb}}MB, {{duration}}s")
        threads = []
        for _ in range(workers):
            t = threading.Thread(target=lambda: [sum(range(10000)) for _ in iter(stop_event.is_set, True)])
            t.daemon = True; t.start(); threads.append(t)
        blob = bytearray(mem_mb * 1024 * 1024)
        time.sleep(duration)
        stop_event.set()
        del blob
        try:
            requests.post(f"{{self.backend_url}}/api/chaos/complete",
                          json={{"event_id": command.get("event_id"),
                                "status": "completed", "result_summary": f"Stress test completed after {{duration}}s"}},
                          headers={{"X-API-Key": self.api_key}}, timeout=5)
        except: pass

    def start(self):
        self._running = True
        threading.Thread(target=self._heartbeat_loop, daemon=True).start()
        threading.Thread(target=self._chaos_loop, daemon=True).start()
        print(f"[MicroPulse] SDK started for service: {{self.service_name}}")

    def stop(self):
        self._running = False
        print("[MicroPulse] SDK stopped.")

    def __enter__(self):
        self.start(); return self

    def __exit__(self, *args):
        self.stop()


if __name__ == "__main__":
    sdk = MicroPulseSDK()
    sdk.start()
    try:
        while True: time.sleep(1)
    except KeyboardInterrupt:
        sdk.stop()
'''


def _generate_nodejs_sdk(service_name: str, api_key: str, backend_url: str) -> str:
    return f'''/**
 * MicroPulse Node.js SDK
 * Service: {service_name}
 * API Key: {api_key}
 */
const os = require('os');
const axios = require('axios');

const API_KEY      = '{api_key}';
const SERVICE_NAME = '{service_name}';
const BACKEND_URL  = '{backend_url}';

class MicroPulseSDK {{
  constructor({{
    apiKey = API_KEY, serviceName = SERVICE_NAME,
    backendUrl = BACKEND_URL,
    heartbeatInterval = 30000, chaosPollInterval = 5000
  }} = {{}}) {{
    this.apiKey            = apiKey;
    this.serviceName       = serviceName;
    this.backendUrl        = backendUrl;
    this.heartbeatInterval = heartbeatInterval;
    this.chaosPollInterval = chaosPollInterval;
    this._running          = false;
    this._customMetadata   = {{}};
    this._responseTime     = null;
    this._startTime        = Date.now();
  }}

  setCustomMetadata(key, value) {{ this._customMetadata[key] = value; }}
  reportResponseTime(ms) {{ this._responseTime = ms; }}

  _getCpuPercent() {{
    const cpus   = os.cpus();
    let idle = 0, total = 0;
    cpus.forEach(cpu => {{
      for (const t in cpu.times) {{ total += cpu.times[t]; }}
      idle += cpu.times.idle;
    }});
    return Math.round((1 - idle / total) * 100);
  }}

  async _sendHeartbeat() {{
    try {{
      const totalMem = os.totalmem(), freeMem = os.freemem();
      const usedMem  = totalMem - freeMem;
      const payload  = {{
        cpu_percent:      this._getCpuPercent(),
        memory_percent:   Math.round((usedMem / totalMem) * 100),
        memory_used_mb:   Math.round(usedMem / 1024 / 1024),
        uptime_seconds:   Math.round(process.uptime()),
        status:           'healthy',
        hostname:         os.hostname(),
        response_time_ms: this._responseTime,
        custom_metadata:  this._customMetadata,
      }};
      const resp = await axios.post(`${{this.backendUrl}}/api/heartbeat`, payload,
        {{ headers: {{ 'X-API-Key': this.apiKey }}, timeout: 10000 }});
      if (resp.data.chaos_pending) console.log('[MicroPulse] Chaos command pending!');
    }} catch(e) {{ console.error('[MicroPulse] Heartbeat error:', e.message); }}
  }}

  async _pollChaos() {{
    try {{
      const resp = await axios.get(`${{this.backendUrl}}/api/chaos/pending`,
        {{ params: {{ api_key: this.apiKey }}, timeout: 10000 }});
      const command = resp.data.command;
      if (command) {{
        console.log('[MicroPulse] Chaos command received:', command.chaos_type);
        if (command.chaos_type === 'pod_kill') {{
          await axios.post(`${{this.backendUrl}}/api/chaos/complete`,
            {{ event_id: command.event_id, status: 'completed', result_summary: 'Process killed' }},
            {{ headers: {{ 'X-API-Key': this.apiKey }} }}).catch(()=>{{}});
          const sig = (command.config && command.config.signal) || 'SIGTERM';
          process.kill(process.pid, sig);
        }}
      }}
    }} catch(e) {{ console.error('[MicroPulse] Chaos poll error:', e.message); }}
  }}

  start() {{
    this._running = true;
    this._hbTimer = setInterval(() => this._sendHeartbeat(), this.heartbeatInterval);
    this._chTimer = setInterval(() => this._pollChaos(), this.chaosPollInterval);
    this._sendHeartbeat();
    console.log(`[MicroPulse] SDK started for: ${{this.serviceName}}`);
    return this;
  }}

  stop() {{
    this._running = false;
    clearInterval(this._hbTimer);
    clearInterval(this._chTimer);
    console.log('[MicroPulse] SDK stopped.');
  }}
}}

module.exports = {{ MicroPulseSDK }};

// Auto-start if run directly
if (require.main === module) {{
  const sdk = new MicroPulseSDK();
  sdk.start();
  process.on('SIGINT', () => {{ sdk.stop(); process.exit(0); }});
}}
'''


# ── Routes ────────────────────────────────────────────────────

@router.get("/sdk/{service_id}/python")
async def download_python_sdk(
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
    service = result.scalar_one_or_none()
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")

    content = _generate_python_sdk(service.name, service.api_key, settings.FRONTEND_URL.replace("5173", "8000"))
    return Response(
        content    = content.encode("utf-8"),
        media_type = "application/octet-stream",
        headers    = {"Content-Disposition": "attachment; filename=micropulse_sdk.py"},
    )


@router.get("/sdk/{service_id}/nodejs")
async def download_nodejs_sdk(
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
    service = result.scalar_one_or_none()
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")

    content = _generate_nodejs_sdk(service.name, service.api_key, settings.FRONTEND_URL.replace("5173", "8000"))
    return Response(
        content    = content.encode("utf-8"),
        media_type = "application/octet-stream",
        headers    = {"Content-Disposition": "attachment; filename=micropulse_sdk.js"},
    )


@router.get("/sdk/{service_id}/snippet")
async def get_sdk_snippet(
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
    service = result.scalar_one_or_none()
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")

    backend_url = "http://localhost:8000"
    return {
        "python_snippet": f"from micropulse_sdk import MicroPulseSDK\nsdk = MicroPulseSDK(api_key='{service.api_key}', service_name='{service.name}')\nsdk.start()",
        "nodejs_snippet": f"const {{ MicroPulseSDK }} = require('./micropulse_sdk');\nconst sdk = new MicroPulseSDK({{ apiKey: '{service.api_key}', serviceName: '{service.name}' }});\nsdk.start();",
        "api_key":        service.api_key,
        "backend_url":    backend_url,
    }
