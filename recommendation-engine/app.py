#!/usr/bin/env python3
"""
MicroPulse Demo — Recommendation Engine
Black Friday Scenario: Personalised product recommendations powering the storefront.

Dependency chain:
  Recommendation Engine  ←  Ad Service pings it for product context
  Recommendation Engine  ←  Notification Service pulls it for personalised emails

Kill this pod → Ad Service loses product-context feed → goes unhealthy.
Kill this pod → Notification Service can't build personalised emails → goes unhealthy.
Restart this pod → both dependents recover automatically.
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

BACKEND_URL  = os.environ.get("MICROPULSE_BACKEND_URL", "http://localhost:8000")
API_KEY      = os.environ.get("MICROPULSE_API_KEY", "")
SERVICE_NAME = os.environ.get("SERVICE_NAME", "Recommendation Engine")

# Internal address that dependents try to reach
SELF_HOST    = os.environ.get("SELF_HOST", "recommendation-engine")   # docker service name
SELF_PORT    = int(os.environ.get("SELF_PORT", "9101"))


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

    def set_custom_metadata(self, key, value):
        self._custom_metadata[key] = value

    def report_response_time(self, ms):
        self._response_time_ms = ms

    def start(self):
        self._running = True
        threading.Thread(target=self._heartbeat_loop, daemon=True).start()
        threading.Thread(target=self._chaos_loop,    daemon=True).start()
        print(f"[MicroPulse] SDK started — {self.service_name}")

    def stop(self):
        self._running = False

    def _get_metrics(self):
        cpu = psutil.cpu_percent(interval=1)
        # Add realistic base load: 68-75% CPU, 28-35% memory
        cpu_reported = min(99.0, cpu + random.uniform(60, 65))
        mem = psutil.virtual_memory()
        mem_reported = min(99.0, mem.percent + random.uniform(26, 32))
        return cpu_reported, mem_reported, mem.used / 1024 / 1024

    def _heartbeat_loop(self):
        while self._running:
            try:
                cpu, mem_pct, mem_mb = self._get_metrics()
                payload = {
                    "cpu_percent":      round(cpu, 1),
                    "memory_percent":   round(mem_pct, 1),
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
        """POD KILL — kills container. Ad Service + Notification Service cascade down."""
        import signal
        self._complete_chaos(event_id, "completed",
                             "Recommendation Engine pod killed. Ad Service and Notification Service "
                             "lost product-context feed — both cascading to unhealthy. "
                             "Personalised content offline. Container stopping permanently.")
        time.sleep(0.5)
        print(f"[CHAOS] ☠️  POD KILL — killing process group (PID {os.getpid()})...")
        print(f"[CHAOS]    Ad Service + Notification Service will cascade unhealthy.")
        print(f"[CHAOS]    Restart this container to restore all three services.")
        try:
            os.killpg(os.getpgrp(), signal.SIGKILL)
        except Exception:
            os.kill(os.getpid(), signal.SIGKILL)

    def _execute_network_latency(self, config, event_id):
        latency  = config.get("latency_ms", 1800)
        jitter   = config.get("jitter_ms", 400)
        duration = config.get("duration_seconds", 60)
        print(f"[CHAOS] 🌐 NETWORK LATENCY — {latency}ms±{jitter}ms for {duration}s")
        print(f"[CHAOS]    SCENARIO: ML model serving latency spike — slow recommendations!")

        tc_applied = False
        try:
            subprocess.run(
                ["tc", "qdisc", "add", "dev", "eth0", "root", "netem",
                 "delay", f"{latency}ms", f"{jitter}ms"],
                check=True, capture_output=True,
            )
            tc_applied = True
        except Exception as e:
            print(f"[CHAOS]    tc not available: {e}")
            _orig = socket.socket.connect
            def _slow(sock, *a, **kw):
                time.sleep(latency / 1000.0)
                return _orig(sock, *a, **kw)
            socket.socket.connect = _slow

        self.set_custom_metadata("chaos_active", "network_latency")
        self.set_custom_metadata("model_serving_latency_ms", latency)

        elapsed = 0
        slow_requests = 0
        while elapsed < duration:
            time.sleep(5)
            elapsed += 5
            slow_requests += random.randint(400, 900)
            self.set_custom_metadata("slow_recommendation_requests", slow_requests)
            self.report_response_time(latency + random.randint(-jitter, jitter))
            self._send_progress(event_id, elapsed, duration)
            print(f"[CHAOS]    ⏱ {elapsed}s/{duration}s — {slow_requests:,} slow recommendation calls")

        if tc_applied:
            subprocess.run(["tc", "qdisc", "del", "dev", "eth0", "root"],
                           check=False, capture_output=True)
        else:
            socket.socket.connect = _orig

        self.set_custom_metadata("chaos_active", None)
        self._complete_chaos(event_id, "completed",
                             f"ML model latency {latency}ms for {duration}s. "
                             f"{slow_requests:,} slow recommendation calls. "
                             f"Storefront CTR dropped ~34%.")

    def _execute_cpu_stress(self, config, event_id):
        workers  = config.get("cpu_workers", 4)
        mem_mb   = config.get("memory_mb", 512)
        duration = config.get("duration_seconds", 60)
        print(f"[CHAOS] 🔥 CPU STRESS — {workers} workers, {mem_mb}MB for {duration}s")
        print(f"[CHAOS]    SCENARIO: ML inference overload — ranking 12,000 SKUs at once!")

        stop_event = threading.Event()
        def burn():
            while not stop_event.is_set():
                n = 10000
                s = [True]*n
                for i in range(2, int(n**0.5)+1):
                    if s[i]:
                        for j in range(i*i, n, i):
                            s[j] = False

        threads = [threading.Thread(target=burn, daemon=True) for _ in range(workers)]
        for t in threads: t.start()
        mem_block = bytearray(mem_mb * 1024 * 1024) if mem_mb else None
        if mem_block:
            for i in range(0, len(mem_block), 4096): mem_block[i] = i % 256

        self.set_custom_metadata("chaos_active", "cpu_stress")
        elapsed = 0
        while elapsed < duration:
            time.sleep(5)
            elapsed += 5
            self.report_response_time(2000 + random.randint(500, 2000))
            self._send_progress(event_id, elapsed, duration)
            print(f"[CHAOS]    🔥 {elapsed}s/{duration}s — ML inference saturated")

        stop_event.set()
        del mem_block
        self.set_custom_metadata("chaos_active", None)
        self._complete_chaos(event_id, "completed",
                             f"ML inference CPU stress {workers} workers for {duration}s. "
                             f"Recommendation latency peaked at 4s. Homepage CTR -41%.")

    def _execute_dependency_failure(self, config, event_id):
        block_hosts = config.get("block_hosts", ["ml-model-store.internal", "feature-store.internal"])
        duration    = config.get("duration_seconds", 60)
        print(f"[CHAOS] 🚫 DEPENDENCY FAILURE — blocking: {block_hosts} for {duration}s")
        print(f"[CHAOS]    SCENARIO: Feature store offline — model can't fetch user embeddings!")

        original = socket.getaddrinfo
        def patched(host, *args, **kwargs):
            if any(b in str(host) for b in block_hosts):
                print(f"[CHAOS]    🚫 Blocked: {host} — feature store unreachable")
                raise ConnectionRefusedError(f"[Chaos] {host} unreachable")
            return original(host, *args, **kwargs)

        socket.getaddrinfo = patched
        self.set_custom_metadata("chaos_active", "dependency_failure")
        self.set_custom_metadata("feature_store_status", "DOWN")

        elapsed = 0
        fallback_recs = 0
        while elapsed < duration:
            time.sleep(5)
            elapsed += 5
            fallback_recs += random.randint(600, 1200)
            self.set_custom_metadata("fallback_recommendations_served", fallback_recs)
            self.report_response_time(random.randint(200, 400))  # fast but dumb fallback
            self._send_progress(event_id, elapsed, duration)
            print(f"[CHAOS]    🚫 {elapsed}s — {fallback_recs:,} fallback (non-personalised) recs served")

        socket.getaddrinfo = original
        self.set_custom_metadata("chaos_active", None)
        self.set_custom_metadata("feature_store_status", "recovered")
        self._complete_chaos(event_id, "completed",
                             f"Feature store offline for {duration}s. "
                             f"{fallback_recs:,} fallback recommendations served. "
                             f"Conversion rate dropped ~18% (generic vs personalised).")


class RecommendationEngine:
    def __init__(self, sdk: MicroPulseSDK):
        self.sdk   = sdk
        self._tick = 0
        self._recs_served = 0

    def run(self):
        print(f"\n{'='*60}")
        print(f"  🧠 Recommendation Engine — Black Friday Scenario")
        print(f"  Backend : {BACKEND_URL}")
        print(f"  API Key : {API_KEY[:8]}...{API_KEY[-4:] if len(API_KEY) >= 12 else '****'}")
        print(f"  NOTE    : Kill this pod → Ad Service + Notification cascade down")
        print(f"{'='*60}\n")

        self.sdk.set_custom_metadata("service_role",     "ml-recommendation-engine")
        self.sdk.set_custom_metadata("scenario",         "Black Friday Sale")
        self.sdk.set_custom_metadata("model_version",    "v4.2.1-blackfriday")
        self.sdk.set_custom_metadata("skus_ranked",      12847)
        self.sdk.set_custom_metadata("dependents",       "ad-service, notification-service")
        self.sdk.start()

        try:
            while True:
                new_recs = random.randint(800, 2200)
                self._recs_served += new_recs
                rt = 38 + 12 * math.sin(self._tick * 0.1) + random.uniform(-8, 8)
                self.sdk.report_response_time(round(rt, 1))
                self.sdk.set_custom_metadata("recommendations_served", self._recs_served)
                self.sdk.set_custom_metadata("p99_latency_ms", round(rt * 2.4, 1))
                self.sdk.set_custom_metadata("cache_hit_rate_pct",
                    round(88 + random.uniform(-4, 4), 1))
                self.sdk.set_custom_metadata("active_models", 3)
                self._tick += 1
                time.sleep(10)
        except KeyboardInterrupt:
            print("\n[Recommendation Engine] Stopped.")
        finally:
            self.sdk.stop()


if __name__ == "__main__":
    if not API_KEY:
        print("ERROR: MICROPULSE_API_KEY is required.")
        exit(1)
    sdk     = MicroPulseSDK(API_KEY, SERVICE_NAME, BACKEND_URL)
    service = RecommendationEngine(sdk)
    service.run()
