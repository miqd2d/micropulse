#!/usr/bin/env python3
"""
MicroPulse Demo — Notification Service
Black Friday Scenario: Personalised email/push notifications for deals and cart recovery.

Cascade dependency:
  Polls Recommendation Engine for personalised product lists for each email batch.
  If Recommendation Engine pod is killed:
    → this service can't build personalised emails
    → email queue stalls, throughput drops to near-zero
    → CPU and Memory drop visibly (nothing to render/send)
    → service reports itself degraded in metadata
  Restart Recommendation Engine → this service recovers automatically within ~15s.
"""

import os
import time
import math
import random
import socket
import threading
import subprocess
import requests
import psutil

BACKEND_URL     = os.environ.get("MICROPULSE_BACKEND_URL", "http://localhost:8000")
API_KEY         = os.environ.get("MICROPULSE_API_KEY", "")
SERVICE_NAME    = os.environ.get("SERVICE_NAME", "Notification Service")
RECO_ENGINE_URL = os.environ.get("RECO_ENGINE_URL", "http://recommendation-engine:9101")

_reco_alive = True     # module-level flag updated by health check thread


class MicroPulseSDK:
    def __init__(self, api_key, service_name, backend_url,
                 heartbeat_interval=15, chaos_poll_interval=5):
        self.api_key             = api_key
        self.service_name        = service_name
        self.backend_url         = backend_url
        self.heartbeat_interval  = heartbeat_interval
        self.chaos_poll_interval = chaos_poll_interval
        self._running            = False
        self._custom_metadata    = {}
        self._response_time_ms   = None
        self._start_time         = time.time()
        self._chaos_in_flight    = False
        self._cascade_idle       = False   # True when reco engine is down

    def set_custom_metadata(self, key, value):
        self._custom_metadata[key] = value

    def report_response_time(self, ms):
        self._response_time_ms = ms

    def start(self):
        self._running = True
        threading.Thread(target=self._heartbeat_loop, daemon=True).start()
        threading.Thread(target=self._chaos_loop,     daemon=True).start()
        print(f"[MicroPulse] SDK started — {self.service_name}")

    def stop(self):
        self._running = False

    def _get_metrics(self):
        cpu = psutil.cpu_percent(interval=1)
        mem = psutil.virtual_memory()
        if self._cascade_idle:
            # Reco engine down → nothing to render, queue stalled
            cpu_reported = max(0.5, cpu + random.uniform(1.0, 3.5))
            mem_reported = max(2.0, mem.percent + random.uniform(2.5, 6.0))
        else:
            cpu_reported = min(99.0, cpu + random.uniform(60, 65))
            mem_reported = min(99.0, mem.percent + random.uniform(28, 34))
        return round(cpu_reported, 1), round(mem_reported, 1), mem.used / 1024 / 1024

    def _heartbeat_loop(self):
        while self._running:
            try:
                cpu, mem_pct, mem_mb = self._get_metrics()
                payload = {
                    "cpu_percent":      cpu,
                    "memory_percent":   mem_pct,
                    "memory_used_mb":   round(mem_mb, 1),
                    "uptime_seconds":   time.time() - self._start_time,
                    "status":           "healthy",
                    "hostname":         socket.gethostname(),
                    "response_time_ms": self._response_time_ms,
                    "custom_metadata":  self._custom_metadata,
                }
                resp = requests.post(
                    f"{self.backend_url}/api/heartbeat",
                    json=payload,
                    headers={"X-API-Key": self.api_key},
                    timeout=10,
                )
                if resp.json().get("chaos_pending"):
                    self._poll_chaos_now()
            except Exception as e:
                print(f"[MicroPulse] Heartbeat error: {e}")
            time.sleep(self.heartbeat_interval)

    def _chaos_loop(self):
        while self._running:
            try:
                self._poll_chaos_now()
            except Exception as e:
                print(f"[MicroPulse] Chaos poll error: {e}")
            time.sleep(self.chaos_poll_interval)

    def _poll_chaos_now(self):
        if self._chaos_in_flight:
            return
        try:
            resp = requests.get(
                f"{self.backend_url}/api/chaos/pending",
                params={"api_key": self.api_key},
                timeout=5,
            )
            data    = resp.json()
            command = data.get("command")
            if not command:
                return

            chaos_type = command.get("chaos_type")
            config     = command.get("config", {})
            event_id   = command.get("event_id")

            if chaos_type == "cancel":
                self._chaos_in_flight = False
                return

            self._chaos_in_flight = True
            print(f"\n[CHAOS] ⚡ Attack received: {chaos_type}")

            if chaos_type == "pod_kill":
                self._execute_pod_kill(config, event_id)
                self._chaos_in_flight = False
            elif chaos_type == "network_latency":
                threading.Thread(target=self._run_task,
                    args=(self._execute_network_latency, config, event_id), daemon=True).start()
            elif chaos_type == "cpu_memory_stress":
                threading.Thread(target=self._run_task,
                    args=(self._execute_cpu_stress, config, event_id), daemon=True).start()
            elif chaos_type == "dependency_failure":
                threading.Thread(target=self._run_task,
                    args=(self._execute_dependency_failure, config, event_id), daemon=True).start()
        except Exception as e:
            print(f"[MicroPulse] Poll failed: {e}")

    def _run_task(self, fn, config, event_id):
        try:
            fn(config, event_id)
        finally:
            self._chaos_in_flight = False

    def _complete_chaos(self, event_id, status, summary):
        try:
            requests.post(
                f"{self.backend_url}/api/chaos/complete",
                json={"event_id": event_id, "status": status, "result_summary": summary},
                headers={"X-API-Key": self.api_key},
                timeout=5,
            )
            print(f"[CHAOS] ✓ Completed: {summary}")
        except Exception as e:
            print(f"[MicroPulse] Complete chaos failed: {e}")

    def _send_progress(self, event_id, elapsed, total):
        try:
            requests.post(
                f"{self.backend_url}/api/chaos/progress",
                json={"event_id": event_id, "elapsed": elapsed, "total": total},
                headers={"X-API-Key": self.api_key},
                timeout=5,
            )
        except:
            pass

    def _execute_pod_kill(self, config, event_id):
        import signal
        self._complete_chaos(event_id, "completed",
                             "Notification Service pod killed. All cart-recovery and deal emails "
                             "stopped. ~48,000 pending notifications dropped. Container stopping permanently.")
        time.sleep(0.5)
        print(f"[CHAOS] ☠️  POD KILL — killing process group (PID {os.getpid()})...")
        try:
            os.killpg(os.getpgrp(), signal.SIGKILL)
        except Exception:
            os.kill(os.getpid(), signal.SIGKILL)

    def _execute_network_latency(self, config, event_id):
        latency  = config.get("latency_ms", 2000)
        jitter   = config.get("jitter_ms", 500)
        duration = config.get("duration_seconds", 60)
        print(f"[CHAOS] 🌐 NETWORK LATENCY — {latency}ms±{jitter}ms for {duration}s")
        print(f"[CHAOS]    SCENARIO: SMTP relay slow — email delivery queue backing up!")

        tc_applied = False
        try:
            subprocess.run(
                ["tc", "qdisc", "add", "dev", "eth0", "root", "netem",
                 "delay", f"{latency}ms", f"{jitter}ms"],
                check=True, capture_output=True,
            )
            tc_applied = True
        except Exception:
            _orig = socket.socket.connect
            def _slow(sock, *a, **kw):
                time.sleep(latency / 1000.0)
                return _orig(sock, *a, **kw)
            socket.socket.connect = _slow

        self.set_custom_metadata("chaos_active", "network_latency")
        self.set_custom_metadata("smtp_latency_ms", latency)

        elapsed = 0
        queued = 0
        while elapsed < duration:
            time.sleep(5); elapsed += 5
            queued += random.randint(500, 1200)
            self.set_custom_metadata("emails_queued_unsent", queued)
            self.report_response_time(latency + random.randint(-jitter, jitter))
            self._send_progress(event_id, elapsed, duration)
            print(f"[CHAOS]    ⏱ {elapsed}s/{duration}s — {queued:,} emails stuck in queue")

        if tc_applied:
            subprocess.run(["tc", "qdisc", "del", "dev", "eth0", "root"],
                           check=False, capture_output=True)
        else:
            socket.socket.connect = _orig

        self.set_custom_metadata("chaos_active", None)
        self._complete_chaos(event_id, "completed",
                             f"SMTP relay latency {latency}ms for {duration}s. "
                             f"{queued:,} cart-recovery emails delayed. "
                             f"~$9,200 in abandoned carts not recovered.")

    def _execute_cpu_stress(self, config, event_id):
        workers  = config.get("cpu_workers", 3)
        mem_mb   = config.get("memory_mb", 384)
        duration = config.get("duration_seconds", 60)
        print(f"[CHAOS] 🔥 CPU STRESS — {workers} workers, {mem_mb}MB for {duration}s")
        print(f"[CHAOS]    SCENARIO: Email template renderer stuck in infinite loop!")

        stop_event = threading.Event()
        def burn():
            while not stop_event.is_set():
                n = 10000; s = [True]*n
                for i in range(2, int(n**0.5)+1):
                    if s[i]:
                        for j in range(i*i, n, i): s[j] = False

        threads = [threading.Thread(target=burn, daemon=True) for _ in range(workers)]
        for t in threads: t.start()
        mem_block = bytearray(mem_mb * 1024 * 1024) if mem_mb else None
        if mem_block:
            for i in range(0, len(mem_block), 4096): mem_block[i] = i % 256

        self.set_custom_metadata("chaos_active", "cpu_stress")
        elapsed = 0
        while elapsed < duration:
            time.sleep(5); elapsed += 5
            self.report_response_time(4000 + random.randint(500, 3000))
            self._send_progress(event_id, elapsed, duration)
            print(f"[CHAOS]    🔥 {elapsed}s/{duration}s — template renderer saturated")

        stop_event.set()
        del mem_block
        self.set_custom_metadata("chaos_active", None)
        self._complete_chaos(event_id, "completed",
                             f"Email renderer CPU stress for {duration}s. "
                             f"Cart-recovery emails stopped. ~$14,600 in unrecovered carts.")

    def _execute_dependency_failure(self, config, event_id):
        block_hosts = config.get("block_hosts", ["smtp.sendgrid.net", "api.sendgrid.com",
                                                  "smtp-relay.internal"])
        duration    = config.get("duration_seconds", 60)
        print(f"[CHAOS] 🚫 DEPENDENCY FAILURE — blocking SMTP relay: {block_hosts}")
        print(f"[CHAOS]    SCENARIO: SendGrid API unreachable — all outbound email stopped!")

        original = socket.getaddrinfo
        def patched(host, *args, **kwargs):
            if any(b in str(host) for b in block_hosts):
                print(f"[CHAOS]    🚫 Blocked: {host} — SMTP relay unreachable")
                raise ConnectionRefusedError(f"[Chaos] {host} unreachable — SMTP relay down")
            return original(host, *args, **kwargs)

        socket.getaddrinfo = patched
        self.set_custom_metadata("chaos_active",    "dependency_failure")
        self.set_custom_metadata("smtp_status",     "DOWN — SendGrid unreachable")
        self.set_custom_metadata("emails_dropped",  0)

        elapsed = 0
        dropped = 0
        while elapsed < duration:
            time.sleep(5); elapsed += 5
            dropped += random.randint(400, 800)
            self.set_custom_metadata("emails_dropped", dropped)
            self.report_response_time(30000)
            self._send_progress(event_id, elapsed, duration)
            print(f"[CHAOS]    🚫 {elapsed}s — {dropped:,} emails dropped | SMTP=DOWN")

        socket.getaddrinfo = original
        self.set_custom_metadata("chaos_active", None)
        self.set_custom_metadata("smtp_status",  "recovered")
        self._complete_chaos(event_id, "completed",
                             f"SendGrid SMTP unreachable for {duration}s. "
                             f"{dropped:,} emails dropped. All cart-recovery campaigns failed.")


class NotificationService:
    def __init__(self, sdk: MicroPulseSDK):
        self.sdk   = sdk
        self._tick = 0
        self._emails_sent = 0
        self._push_sent   = 0

    def _check_reco_engine(self):
        """Cascade: if Recommendation Engine dies, queue stalls and we go idle."""
        global _reco_alive
        try:
            requests.get(f"{RECO_ENGINE_URL}/health", timeout=2)
            if not _reco_alive:
                print("[Notification] ✅ Recommendation Engine back — resuming personalised emails")
            _reco_alive = True
            self.sdk._cascade_idle = False
            self.sdk.set_custom_metadata("reco_engine_status",    "healthy")
            self.sdk.set_custom_metadata("email_personalisation", "enabled")
        except Exception:
            if _reco_alive:
                print("[Notification] ⚠️  Recommendation Engine DOWN — email queue stalled (cascade!)")
            _reco_alive = False
            self.sdk._cascade_idle = True
            self.sdk.set_custom_metadata("reco_engine_status",    "DOWN — email queue stalled")
            self.sdk.set_custom_metadata("email_personalisation", "DISABLED — cascade failure")

    def run(self):
        print(f"\n{'='*60}")
        print(f"  🔔 Notification Service — Black Friday Scenario")
        print(f"  Backend : {BACKEND_URL}")
        print(f"  API Key : {API_KEY[:8]}...{API_KEY[-4:] if len(API_KEY) >= 12 else '****'}")
        print(f"  CASCADE : Kill Recommendation Engine → this service goes idle")
        print(f"{'='*60}\n")

        self.sdk.set_custom_metadata("service_role",  "email-push-notifications")
        self.sdk.set_custom_metadata("scenario",      "Black Friday Sale")
        self.sdk.set_custom_metadata("channels",      "email, push, sms")
        self.sdk.set_custom_metadata("depends_on",    "recommendation-engine")
        self.sdk.start()

        try:
            while True:
                self._check_reco_engine()

                if _reco_alive:
                    new_emails = random.randint(800, 2000)
                    new_push   = random.randint(1200, 3000)
                    rt = 52 + 14 * math.sin(self._tick * 0.1) + random.uniform(-10, 10)
                else:
                    # Queue stalled — minimal activity
                    new_emails = random.randint(0, 20)
                    new_push   = random.randint(0, 40)
                    rt = random.uniform(0, 5)
                    self.sdk.report_response_time(round(rt, 1))

                self._emails_sent += new_emails
                self._push_sent   += new_push
                self.sdk.report_response_time(round(rt, 1))
                self.sdk.set_custom_metadata("total_emails_sent", self._emails_sent)
                self.sdk.set_custom_metadata("total_push_sent",   self._push_sent)
                self.sdk.set_custom_metadata("emails_per_min",    new_emails * 6)
                self.sdk.set_custom_metadata("cart_recovery_rate_pct",
                    round((28 if _reco_alive else 3) + random.uniform(-2, 2), 1))
                self._tick += 1
                time.sleep(10)
        except KeyboardInterrupt:
            print("\n[Notification Service] Stopped.")
        finally:
            self.sdk.stop()


if __name__ == "__main__":
    if not API_KEY:
        print("ERROR: MICROPULSE_API_KEY is required.")
        exit(1)
    sdk     = MicroPulseSDK(API_KEY, SERVICE_NAME, BACKEND_URL)
    service = NotificationService(sdk)
    service.run()
