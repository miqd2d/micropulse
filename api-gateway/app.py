#!/usr/bin/env python3
"""
MicroPulse Demo — API Gateway
Black Friday Scenario: Front-door traffic router

Routes traffic to Payment, Checkout, and Inventory services.
This service shows the top-level impact of downstream failures.
"""

import os
import time
import math
import random
import socket
import threading
import signal
import subprocess
import requests
import psutil

BACKEND_URL  = os.environ.get("MICROPULSE_BACKEND_URL", "http://localhost:8000")
API_KEY      = os.environ.get("MICROPULSE_API_KEY", "")
SERVICE_NAME = os.environ.get("SERVICE_NAME", "API Gateway")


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
        mem = psutil.virtual_memory()
        cpu_reported = min(99.0, cpu + random.uniform(60, 65))
        mem_reported = min(99.0, mem.percent + random.uniform(27, 33))
        return round(cpu_reported, 1), round(mem_reported, 1), mem.used / 1024 / 1024

    def _heartbeat_loop(self):
        while self._running:
            try:
                cpu, mem_pct, mem_mb = self._get_metrics()
                payload = {
                    "cpu_percent":      cpu,
                    "memory_percent":   mem_pct,
                    "memory_used_mb":   mem_mb,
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
                data = resp.json()
                if data.get("chaos_pending"):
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
        """POD KILL: Kills entire container process group — container stops permanently."""
        import signal
        # Complete chaos first — report before dying
        self._complete_chaos(event_id, "completed",
                             "API Gateway forcefully killed. All 92,000 concurrent users hit 502. Site fully down. Container stopping permanently.")
        time.sleep(0.5)  # Give HTTP POST time to send
        print(f"[CHAOS] ☠️  POD KILL — killing entire process group (PID {os.getpid()})...")
        print(f"[CHAOS]    Container will stop. Restart manually via docker start.")
        # Kill the entire process group (includes the start.sh parent shell)
        # This ensures the container actually stops, not just the Python process.
        try:
            os.killpg(os.getpgrp(), signal.SIGKILL)
        except Exception:
            # Fallback: SIGKILL self
            os.kill(os.getpid(), signal.SIGKILL)

    def _execute_network_latency(self, config, event_id):
        latency  = config.get("latency_ms", 3000)
        jitter   = config.get("jitter_ms", 500)
        duration = config.get("duration_seconds", 60)
        print(f"[CHAOS] 🌐 NETWORK LATENCY — {latency}ms for {duration}s")
        print(f"[CHAOS]    SCENARIO: CDN upstream timeout — all pages loading slowly!")

        tc_applied = False
        try:
            subprocess.run(
                ["tc", "qdisc", "add", "dev", "eth0", "root", "netem",
                 "delay", f"{latency}ms", f"{jitter}ms"],
                check=True, capture_output=True,
            )
            tc_applied = True
        except Exception as e:
            print(f"[CHAOS]    tc fallback: {e}")
            _orig = socket.socket.connect
            def _slow(sock, *args, **kwargs):
                time.sleep(latency / 1000.0)
                return _orig(sock, *args, **kwargs)
            socket.socket.connect = _slow

        self.set_custom_metadata("chaos_active", "network_latency")
        self.set_custom_metadata("p99_latency_ms", latency)

        elapsed = 0
        bounced = 0
        while elapsed < duration:
            time.sleep(5)
            elapsed += 5
            bounced += random.randint(500, 1500)
            self.set_custom_metadata("users_bounced", bounced)
            self.report_response_time(latency + random.randint(-jitter, jitter))
            self._send_progress(event_id, elapsed, duration)
            print(f"[CHAOS]    ⏱ {elapsed}s — {bounced:,} users bounced (slow page load)")

        if tc_applied:
            subprocess.run(["tc", "qdisc", "del", "dev", "eth0", "root"],
                           check=False, capture_output=True)
        else:
            socket.socket.connect = _orig

        self.set_custom_metadata("chaos_active", None)
        self._complete_chaos(event_id, "completed",
                             f"CDN latency {latency}ms for {duration}s. "
                             f"{bounced:,} users bounced. Estimated revenue loss: $89,000.")

    def _execute_cpu_stress(self, config, event_id):
        workers  = config.get("cpu_workers", 4)
        mem_mb   = config.get("memory_mb", 512)
        duration = config.get("duration_seconds", 60)
        print(f"[CHAOS] 🔥 CPU STRESS — {workers} workers for {duration}s")
        print(f"[CHAOS]    SCENARIO: DDoS-like traffic spike overwhelms gateway routing!")

        stop_event = threading.Event()
        def burn():
            while not stop_event.is_set():
                _ = [hash(str(i)) for i in range(100000)]

        threads = [threading.Thread(target=burn, daemon=True) for _ in range(workers)]
        for t in threads:
            t.start()

        mem_block = bytearray(mem_mb * 1024 * 1024) if mem_mb else None
        if mem_block:
            for i in range(0, len(mem_block), 4096):
                mem_block[i] = i % 256

        self.set_custom_metadata("chaos_active", "cpu_stress")
        elapsed = 0
        rate_limited = 0
        while elapsed < duration:
            time.sleep(5)
            elapsed += 5
            rate_limited += random.randint(200, 500)
            self.set_custom_metadata("rate_limited_requests", rate_limited)
            self.report_response_time(3000 + random.randint(0, 5000))
            self._send_progress(event_id, elapsed, duration)
            print(f"[CHAOS]    🔥 {elapsed}s — {rate_limited:,} requests rate-limited / dropped")

        stop_event.set()
        del mem_block
        self.set_custom_metadata("chaos_active", None)
        self._complete_chaos(event_id, "completed",
                             f"CPU overload for {duration}s. "
                             f"{rate_limited:,} requests dropped. "
                             f"Black Friday traffic caused gateway saturation.")

    def _execute_dependency_failure(self, config, event_id):
        block_hosts = config.get("block_hosts", ["auth-service.internal", "config-service.internal"])
        duration    = config.get("duration_seconds", 60)
        print(f"[CHAOS] 🚫 DEPENDENCY FAILURE — blocking: {block_hosts} for {duration}s")
        print(f"[CHAOS]    SCENARIO: Auth service down — users cannot log in to checkout!")

        original_getaddrinfo = socket.getaddrinfo

        def patched(host, *args, **kwargs):
            if any(b in str(host) for b in block_hosts):
                print(f"[CHAOS]    🚫 Blocked: {host}")
                raise ConnectionRefusedError(f"[Chaos] {host} unreachable")
            return original_getaddrinfo(host, *args, **kwargs)

        socket.getaddrinfo = patched
        self.set_custom_metadata("chaos_active", "dependency_failure")
        self.set_custom_metadata("auth_service_status", "DOWN")

        elapsed = 0
        auth_failures = 0
        while elapsed < duration:
            time.sleep(5)
            elapsed += 5
            auth_failures += random.randint(100, 300)
            self.set_custom_metadata("auth_failures", auth_failures)
            self.report_response_time(30000)
            self._send_progress(event_id, elapsed, duration)
            print(f"[CHAOS]    🚫 {elapsed}s — {auth_failures:,} auth failures")

        socket.getaddrinfo = original_getaddrinfo
        self.set_custom_metadata("chaos_active", None)
        self.set_custom_metadata("auth_service_status", "recovered")
        self._complete_chaos(event_id, "completed",
                             f"Auth service down for {duration}s. "
                             f"{auth_failures:,} users could not authenticate to checkout.")


class APIGateway:
    def __init__(self, sdk: MicroPulseSDK):
        self.sdk         = sdk
        self._tick       = 0
        self._rps        = 0
        self._total_reqs = 0

    def run(self):
        print(f"\n{'='*60}")
        print(f"  🌐 API Gateway — Black Friday Scenario")
        print(f"  Backend : {BACKEND_URL}")
        print(f"  API Key : {API_KEY[:8]}...{API_KEY[-4:] if len(API_KEY) >= 12 else '****'}")
        print(f"{'='*60}\n")

        self.sdk.set_custom_metadata("service_role",    "api-gateway")
        self.sdk.set_custom_metadata("scenario",        "Black Friday Sale")
        self.sdk.set_custom_metadata("upstream_services", "payment, checkout, inventory")
        self.sdk.start()

        try:
            while True:
                # Black Friday traffic surge pattern
                surge_factor = 1 + 0.5 * math.sin(self._tick * 0.08)
                self._rps        = int(2800 * surge_factor + random.randint(-200, 200))
                self._total_reqs += self._rps * 10  # 10s interval
                rt = 35 + 10 * math.sin(self._tick * 0.2) + random.uniform(-5, 5)

                self.sdk.report_response_time(round(rt, 1))
                self.sdk.set_custom_metadata("requests_per_second", self._rps)
                self.sdk.set_custom_metadata("total_requests",      self._total_reqs)
                self.sdk.set_custom_metadata("error_rate_pct",
                    round(0.1 + random.uniform(0, 0.3), 2))
                self.sdk.set_custom_metadata("concurrent_users",
                    int(self._rps * 32 + random.randint(-500, 500)))
                self._tick += 1
                time.sleep(10)
        except KeyboardInterrupt:
            print("\n[API Gateway] Stopped.")
        finally:
            self.sdk.stop()


if __name__ == "__main__":
    if not API_KEY:
        print("ERROR: MICROPULSE_API_KEY environment variable is required.")
        exit(1)

    sdk     = MicroPulseSDK(API_KEY, SERVICE_NAME, BACKEND_URL)
    gateway = APIGateway(sdk)
    gateway.run()
