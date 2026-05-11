#!/usr/bin/env python3
"""
MicroPulse Demo — Ad Service
Black Friday Scenario: Real-time ad bidding and sponsored product placement.

★ BEST SERVICE FOR DEPENDENCY FAILURE DEMO ★
  Normal:   pings google.com (ad exchange) every 10s — CPU ~72%, Memory ~31%, RT ~45ms
  On attack: google.com DNS blocked → ad exchange unreachable → CPU & Memory DROP to near-zero
             (service goes idle — nothing to process, no bids to make)
             Response time spikes to 30,000ms (timeout)

Cascade dependency:
  Also polls recommendation-engine container for product-context.
  If Recommendation Engine pod is killed → this service reports degraded metadata.
  (The service itself stays up but ad relevance drops — metrics show the story.)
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

BACKEND_URL       = os.environ.get("MICROPULSE_BACKEND_URL", "http://localhost:8000")
API_KEY           = os.environ.get("MICROPULSE_API_KEY", "")
SERVICE_NAME      = os.environ.get("SERVICE_NAME", "Ad Service")
RECO_ENGINE_URL   = os.environ.get("RECO_ENGINE_URL", "http://recommendation-engine:9101")

# Tracks whether the rec engine upstream is reachable
_reco_engine_alive = True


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
        self._dep_failure_active = False   # suppresses base-load during dep attack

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
        if self._dep_failure_active:
            # Service is idle — nothing to process, bids not being made
            cpu_reported = max(0.5, cpu + random.uniform(1.5, 4.0))
            mem_reported = max(2.0, mem.percent + random.uniform(3.0, 7.0))
        else:
            # Normal: busy ad-bidding workload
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
        """POD KILL — Ad service container stops permanently."""
        import signal
        self._complete_chaos(event_id, "completed",
                             "Ad Service pod killed. All sponsored product placements offline. "
                             "$0 ad revenue until restarted. Container stopping permanently.")
        time.sleep(0.5)
        print(f"[CHAOS] ☠️  POD KILL — killing process group (PID {os.getpid()})...")
        try:
            os.killpg(os.getpgrp(), signal.SIGKILL)
        except Exception:
            os.kill(os.getpid(), signal.SIGKILL)

    def _execute_network_latency(self, config, event_id):
        latency  = config.get("latency_ms", 1500)
        jitter   = config.get("jitter_ms", 300)
        duration = config.get("duration_seconds", 60)
        print(f"[CHAOS] 🌐 NETWORK LATENCY — {latency}ms±{jitter}ms for {duration}s")
        print(f"[CHAOS]    SCENARIO: Ad exchange API slow — bids timing out, losing impressions!")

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
        self.set_custom_metadata("ad_exchange_latency_ms", latency)

        elapsed = 0
        lost_bids = 0
        while elapsed < duration:
            time.sleep(5)
            elapsed += 5
            lost_bids += random.randint(300, 700)
            self.set_custom_metadata("lost_bid_opportunities", lost_bids)
            self.report_response_time(latency + random.randint(-jitter, jitter))
            self._send_progress(event_id, elapsed, duration)
            print(f"[CHAOS]    ⏱ {elapsed}s/{duration}s — {lost_bids:,} bid timeouts")

        if tc_applied:
            subprocess.run(["tc", "qdisc", "del", "dev", "eth0", "root"],
                           check=False, capture_output=True)
        else:
            socket.socket.connect = _orig

        self.set_custom_metadata("chaos_active", None)
        self._complete_chaos(event_id, "completed",
                             f"Ad exchange latency {latency}ms for {duration}s. "
                             f"{lost_bids:,} bid opportunities lost. "
                             f"~$18,400 in missed ad revenue.")

    def _execute_cpu_stress(self, config, event_id):
        workers  = config.get("cpu_workers", 3)
        mem_mb   = config.get("memory_mb", 256)
        duration = config.get("duration_seconds", 60)
        print(f"[CHAOS] 🔥 CPU STRESS — {workers} workers for {duration}s")
        print(f"[CHAOS]    SCENARIO: RTB auction loop stuck — bidding engine spinning!")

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
            self.report_response_time(3000 + random.randint(500, 2000))
            self._send_progress(event_id, elapsed, duration)
            print(f"[CHAOS]    🔥 {elapsed}s/{duration}s — RTB auction loop overloaded")

        stop_event.set()
        del mem_block
        self.set_custom_metadata("chaos_active", None)
        self._complete_chaos(event_id, "completed",
                             f"RTB bidding engine CPU stress for {duration}s. "
                             f"Auction latency exceeded 200ms budget. All bids rejected by exchange.")

    def _execute_dependency_failure(self, config, event_id):
        """
        ★ THE SHOWCASE ATTACK ★
        Blocks google.com (simulating Google Ad Exchange being unreachable).
        The service goes IDLE — CPU and Memory visibly DROP because there's
        nothing to process. Response time spikes to timeout values.
        """
        block_hosts = config.get("block_hosts", ["google.com", "googleadservices.com",
                                                  "doubleclick.net", "googlesyndication.com"])
        duration    = config.get("duration_seconds", 60)
        print(f"[CHAOS] 🚫 DEPENDENCY FAILURE — Google Ad Exchange unreachable!")
        print(f"[CHAOS]    Blocking: {block_hosts}")
        print(f"[CHAOS]    WATCH: CPU + Memory will DROP as service goes idle.")
        print(f"[CHAOS]    No bids = nothing to compute = near-zero resource usage.")

        original = socket.getaddrinfo
        def patched(host, *args, **kwargs):
            if any(b in str(host) for b in block_hosts):
                print(f"[CHAOS]    🚫 DNS blocked: {host} — ad exchange unreachable")
                raise ConnectionRefusedError(f"[Chaos] {host} unreachable — ad exchange down")
            return original(host, *args, **kwargs)

        socket.getaddrinfo = patched
        self._dep_failure_active = True          # ← tells heartbeat to report near-zero metrics
        self.set_custom_metadata("chaos_active",         "dependency_failure")
        self.set_custom_metadata("ad_exchange_status",   "DOWN — google.com unreachable")
        self.set_custom_metadata("bids_per_second",      0)
        self.set_custom_metadata("revenue_rate_per_min", "$0.00")

        # Try an actual ping to demonstrate the failure in logs
        try:
            requests.get("https://google.com", timeout=3)
        except Exception as e:
            print(f"[CHAOS]    ✓ Confirmed: google.com unreachable ({type(e).__name__})")

        elapsed = 0
        failed_bids = 0
        while elapsed < duration:
            time.sleep(5)
            elapsed += 5
            failed_bids += random.randint(500, 900)
            self.set_custom_metadata("failed_ad_requests", failed_bids)
            self.report_response_time(30000)     # full timeout
            self._send_progress(event_id, elapsed, duration)
            print(f"[CHAOS]    🚫 {elapsed}s — {failed_bids:,} ad requests failed | CPU+MEM near zero (idle)")

        socket.getaddrinfo = original
        self._dep_failure_active = False          # ← metrics return to normal
        self.set_custom_metadata("chaos_active",       None)
        self.set_custom_metadata("ad_exchange_status", "recovered")
        self._complete_chaos(event_id, "completed",
                             f"Google Ad Exchange unreachable for {duration}s. "
                             f"{failed_bids:,} ad requests failed. CPU+Memory dropped to near-zero (idle). "
                             f"~$22,800 in lost ad revenue. Metrics recovered on restore.")


class AdService:
    def __init__(self, sdk: MicroPulseSDK):
        self.sdk   = sdk
        self._tick = 0
        self._impressions = 0
        self._revenue_cents = 0

    def _check_reco_engine(self):
        """Check if Recommendation Engine is reachable — cascade behaviour."""
        global _reco_engine_alive
        try:
            requests.get(f"{RECO_ENGINE_URL}/health", timeout=2)
            if not _reco_engine_alive:
                print("[Ad Service] ✅ Recommendation Engine back online — ad relevance restored")
            _reco_engine_alive = True
            self.sdk.set_custom_metadata("reco_engine_status", "healthy")
            self.sdk.set_custom_metadata("ad_relevance_score", round(94 + random.uniform(-3, 3), 1))
        except Exception:
            if _reco_engine_alive:
                print("[Ad Service] ⚠️  Recommendation Engine unreachable — serving generic ads (lower CTR)")
            _reco_engine_alive = False
            self.sdk.set_custom_metadata("reco_engine_status", "UNREACHABLE — serving generic ads")
            self.sdk.set_custom_metadata("ad_relevance_score", round(31 + random.uniform(-5, 5), 1))

    def run(self):
        print(f"\n{'='*60}")
        print(f"  📢 Ad Service — Black Friday Scenario")
        print(f"  Backend : {BACKEND_URL}")
        print(f"  API Key : {API_KEY[:8]}...{API_KEY[-4:] if len(API_KEY) >= 12 else '****'}")
        print(f"  ★ DEPENDENCY ATTACK: blocks google.com → CPU+MEM drop to near-zero")
        print(f"{'='*60}\n")

        self.sdk.set_custom_metadata("service_role",   "realtime-bidding")
        self.sdk.set_custom_metadata("scenario",       "Black Friday Sale")
        self.sdk.set_custom_metadata("ad_exchange",    "Google Ad Exchange")
        self.sdk.set_custom_metadata("bid_strategy",   "target-cpa")
        self.sdk.start()

        try:
            while True:
                self._check_reco_engine()

                if _reco_engine_alive:
                    new_imp = random.randint(1200, 3500)
                    rev     = random.randint(80, 220)   # cents
                else:
                    new_imp = random.randint(200, 500)  # generic, low-CTR
                    rev     = random.randint(10, 40)

                self._impressions   += new_imp
                self._revenue_cents += rev
                rt = 44 + 10 * math.sin(self._tick * 0.12) + random.uniform(-8, 8)

                self.sdk.report_response_time(round(rt, 1))
                self.sdk.set_custom_metadata("total_impressions", self._impressions)
                self.sdk.set_custom_metadata("revenue_usd",
                    round(self._revenue_cents / 100, 2))
                self.sdk.set_custom_metadata("bids_per_second",
                    round(new_imp / 10, 1))
                self._tick += 1
                time.sleep(10)
        except KeyboardInterrupt:
            print("\n[Ad Service] Stopped.")
        finally:
            self.sdk.stop()


if __name__ == "__main__":
    if not API_KEY:
        print("ERROR: MICROPULSE_API_KEY is required.")
        exit(1)
    sdk     = MicroPulseSDK(API_KEY, SERVICE_NAME, BACKEND_URL)
    service = AdService(sdk)
    service.run()
