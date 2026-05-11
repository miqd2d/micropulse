#!/usr/bin/env python3
"""
MicroPulse Demo — Payment Service
Black Friday Scenario: Payment processing service

This service simulates a payment processor.
It will be the target of chaos attacks during the demo.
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

# ─────────────────────────────────────────────
# SDK — inline (no import needed, already here)
# ─────────────────────────────────────────────

BACKEND_URL  = os.environ.get("MICROPULSE_BACKEND_URL", "http://localhost:8000")
API_KEY      = os.environ.get("MICROPULSE_API_KEY", "")
SERVICE_NAME = os.environ.get("SERVICE_NAME", "Payment Service")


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
                threading.Thread(
                    target=self._run_task,
                    args=(self._execute_network_latency, config, event_id),
                    daemon=True,
                ).start()
            elif chaos_type == "cpu_memory_stress":
                threading.Thread(
                    target=self._run_task,
                    args=(self._execute_cpu_stress, config, event_id),
                    daemon=True,
                ).start()
            elif chaos_type == "dependency_failure":
                threading.Thread(
                    target=self._run_task,
                    args=(self._execute_dependency_failure, config, event_id),
                    daemon=True,
                ).start()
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
                             "Payment pod forcefully killed. All 847 pending transactions dropped. Container stopping permanently.")
        time.sleep(0.5)  # Give HTTP POST time to send
        print(f"[CHAOS] ☠️  POD KILL — killing entire process group (PID {os.getpid()})...")
        print(f"[CHAOS]    Container will stop. Restart manually via docker start.")
        # Kill the entire process group (includes the start.sh parent shell)
        # This ensures the container actually stops, not just the Python process.
        try:
            os.killpg(os.getpgrp(), signal.SIGKILL)
        except Exception:
            # Fallback: SIGKILL self
            os.kill(os.getpid(), signal.SIGKILL)  # Non-zero → start.sh treats as crash → 300s restart delay

    def _execute_network_latency(self, config, event_id):
        """Attack #2 — NETWORK LATENCY: Payment gateway becomes slow."""
        latency  = config.get("latency_ms", 2000)
        jitter   = config.get("jitter_ms", 500)
        duration = config.get("duration_seconds", 60)
        print(f"[CHAOS] 🌐 NETWORK LATENCY — {latency}ms±{jitter}ms for {duration}s")
        print(f"[CHAOS]    SCENARIO: Payment gateway API is experiencing high latency!")
        print(f"[CHAOS]    Checkout pages will time out. Customers losing carts.")

        # Try tc (Linux traffic control) first — works perfectly in Docker
        tc_applied = False
        try:
            subprocess.run(
                ["tc", "qdisc", "add", "dev", "eth0", "root", "netem",
                 "delay", f"{latency}ms", f"{jitter}ms"],
                check=True, capture_output=True,
            )
            tc_applied = True
            print(f"[CHAOS]    tc qdisc applied to eth0 ✓")
        except Exception as tc_err:
            print(f"[CHAOS]    tc not available ({tc_err}), using socket monkey-patch")
            # Fallback: monkey-patch socket.connect
            _orig_connect = socket.socket.connect
            def _slow_connect(sock, *args, **kwargs):
                time.sleep(latency / 1000.0)
                return _orig_connect(sock, *args, **kwargs)
            socket.socket.connect = _slow_connect

        # Update service metadata to show degraded state
        self.set_custom_metadata("payment_gateway_latency_ms", latency)
        self.set_custom_metadata("checkout_timeouts", 0)
        self.set_custom_metadata("chaos_active", "network_latency")

        elapsed = 0
        timeouts = 0
        while elapsed < duration:
            time.sleep(5)
            elapsed += 5
            # Simulate increasing timeouts
            timeouts += random.randint(12, 30)
            self.set_custom_metadata("checkout_timeouts", timeouts)
            self.report_response_time(latency + random.randint(-jitter, jitter))
            self._send_progress(event_id, elapsed, duration)
            print(f"[CHAOS]    ⏱ {elapsed}s/{duration}s — {timeouts} checkout timeouts so far")

        # Restore
        if tc_applied:
            subprocess.run(["tc", "qdisc", "del", "dev", "eth0", "root"],
                           check=False, capture_output=True)
            print("[CHAOS]    tc qdisc removed ✓")
        else:
            socket.socket.connect = _orig_connect

        self.set_custom_metadata("chaos_active", None)
        self.set_custom_metadata("payment_gateway_latency_ms", None)
        self._complete_chaos(event_id, "completed",
                             f"Network latency {latency}ms injected for {duration}s. "
                             f"~{timeouts} checkout timeouts. Revenue impact: critical.")

    def _execute_cpu_stress(self, config, event_id):
        """Attack #1 — CPU STRESS: Payment service overwhelmed by Black Friday traffic."""
        workers  = config.get("cpu_workers", 4)
        mem_mb   = config.get("memory_mb", 256)
        duration = config.get("duration_seconds", 60)
        print(f"[CHAOS] 🔥 CPU STRESS — {workers} workers, {mem_mb}MB RAM for {duration}s")
        print(f"[CHAOS]    SCENARIO: Black Friday traffic spike — Payment service at 100% CPU!")
        print(f"[CHAOS]    Transaction processing queue is backing up.")

        stop_event = threading.Event()

        def burn_cpu():
            while not stop_event.is_set():
                # Real CPU work — prime sieve
                n = 10000
                sieve = [True] * n
                for i in range(2, int(n**0.5)+1):
                    if sieve[i]:
                        for j in range(i*i, n, i):
                            sieve[j] = False

        threads = [threading.Thread(target=burn_cpu, daemon=True) for _ in range(workers)]
        for t in threads:
            t.start()

        # Allocate memory block
        mem_block = bytearray(mem_mb * 1024 * 1024) if mem_mb else None
        # Touch memory pages to force allocation
        if mem_block:
            for i in range(0, len(mem_block), 4096):
                mem_block[i] = i % 256

        self.set_custom_metadata("chaos_active", "cpu_stress")
        self.set_custom_metadata("queue_backlog", 0)

        elapsed = 0
        backlog = 0
        while elapsed < duration:
            time.sleep(5)
            elapsed += 5
            backlog += random.randint(80, 200)
            self.set_custom_metadata("queue_backlog", backlog)
            self.report_response_time(1000 + random.randint(500, 3000))
            self._send_progress(event_id, elapsed, duration)
            cpu_now = psutil.cpu_percent(interval=0.1)
            print(f"[CHAOS]    🔥 {elapsed}s/{duration}s — CPU={cpu_now:.0f}% — queue backlog: {backlog} txns")

        stop_event.set()
        del mem_block
        self.set_custom_metadata("chaos_active", None)
        self._complete_chaos(event_id, "completed",
                             f"CPU stress {workers} workers for {duration}s. "
                             f"Payment queue backlog reached {backlog} transactions. "
                             f"~$127,000 in stalled transactions.")

    def _execute_dependency_failure(self, config, event_id):
        """Attack #3 — DEPENDENCY FAILURE: Payment processor API goes down."""
        block_hosts = config.get("block_hosts", ["stripe.com", "payment-gateway.internal"])
        duration    = config.get("duration_seconds", 60)
        print(f"[CHAOS] 🚫 DEPENDENCY FAILURE — blocking: {block_hosts} for {duration}s")
        print(f"[CHAOS]    SCENARIO: Stripe API is unreachable! Payment processor is down.")
        print(f"[CHAOS]    All new payments will fail. Existing sessions hanging.")

        original_getaddrinfo = socket.getaddrinfo

        def patched_getaddrinfo(host, *args, **kwargs):
            if any(blocked in str(host) for blocked in block_hosts):
                print(f"[CHAOS]    🚫 DNS blocked: {host} — simulating unreachable payment gateway")
                raise ConnectionRefusedError(
                    f"[MicroPulse Chaos] {host} is unreachable — payment processor down"
                )
            return original_getaddrinfo(host, *args, **kwargs)

        socket.getaddrinfo = patched_getaddrinfo
        self.set_custom_metadata("chaos_active", "dependency_failure")
        self.set_custom_metadata("payment_processor_status", "DOWN")
        self.set_custom_metadata("failed_transactions", 0)

        elapsed = 0
        failed  = 0
        while elapsed < duration:
            time.sleep(5)
            elapsed += 5
            failed += random.randint(25, 60)
            self.set_custom_metadata("failed_transactions", failed)
            self.report_response_time(30000)  # Timeout-like response time
            self._send_progress(event_id, elapsed, duration)
            print(f"[CHAOS]    🚫 {elapsed}s/{duration}s — {failed} payments failed | gateway=DOWN")

        socket.getaddrinfo = original_getaddrinfo
        self.set_custom_metadata("chaos_active", None)
        self.set_custom_metadata("payment_processor_status", "recovered")
        self._complete_chaos(event_id, "completed",
                             f"Payment processor (Stripe) unreachable for {duration}s. "
                             f"{failed} transactions failed. "
                             f"~$43,000 in lost sales.")


# ─────────────────────────────────────────────
# PAYMENT SERVICE SIMULATION
# ─────────────────────────────────────────────

class PaymentService:
    """Simulates a Black Friday payment processing service."""

    def __init__(self, sdk: MicroPulseSDK):
        self.sdk           = sdk
        self._running      = False
        self._tick         = 0
        self._txn_count    = 0
        self._success_rate = 99.8

    def _simulate_activity(self):
        """Simulate payment processing metrics."""
        # Black Friday traffic pattern — ramp up over time
        base_tps = 45 + 15 * math.sin(self._tick * 0.1)  # transactions/sec spike
        rt       = 85 + 30 * math.sin(self._tick * 0.2) + random.uniform(-20, 20)

        self._txn_count += int(base_tps)
        self.sdk.report_response_time(round(rt, 1))
        self.sdk.set_custom_metadata("transactions_processed", self._txn_count)
        self.sdk.set_custom_metadata("success_rate_pct",       round(self._success_rate, 2))
        self.sdk.set_custom_metadata("tps",                    round(base_tps, 1))
        self.sdk.set_custom_metadata("scenario",               "Black Friday Sale")
        self.sdk.set_custom_metadata("service_role",           "payment-processor")
        self._tick += 1

    def run(self):
        self._running = True
        print(f"\n{'='*60}")
        print(f"  💳 Payment Service — Black Friday Scenario")
        print(f"  Backend : {BACKEND_URL}")
        print(f"  API Key : {API_KEY[:8]}...{API_KEY[-4:] if len(API_KEY) >= 12 else '****'}")
        print(f"{'='*60}\n")

        self.sdk.start()

        try:
            while True:
                self._simulate_activity()
                time.sleep(10)
        except KeyboardInterrupt:
            print("\n[Payment Service] Stopped.")
        finally:
            self.sdk.stop()


if __name__ == "__main__":
    if not API_KEY:
        print("ERROR: MICROPULSE_API_KEY environment variable is required.")
        print("  Set it to the API key shown in the MicroPulse dashboard.")
        exit(1)

    sdk     = MicroPulseSDK(API_KEY, SERVICE_NAME, BACKEND_URL)
    service = PaymentService(sdk)
    service.run()
