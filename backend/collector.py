"""
Bandwidth collector — the heart of NetStat.

Runs a background polling loop that:
  1. Reads system-wide network IO counters (accurate totals)
  2. Reads per-process IO counters where available (approximate per-app)
  3. Extracts active connections per process
  4. Feeds remote IPs to the domain resolver
  5. Writes everything to SQLite

The collector exposes "live_stats" that the API can read for
real-time dashboard data without hitting the database.
"""

import logging
import socket
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

import psutil

from . import config
from . import database as db
from .domain_resolver import DomainResolver

logger = logging.getLogger(__name__)


@dataclass
class LiveSnapshot:
    """In-memory snapshot of the latest bandwidth readings.

    Updated every poll cycle; read by the API for the /stats/live endpoint.
    No database hit required for live data.
    """
    timestamp: str = ""
    bytes_sent_per_sec: float = 0.0
    bytes_recv_per_sec: float = 0.0
    total_bytes_sent: int = 0
    total_bytes_recv: int = 0
    active_connections: int = 0


class BandwidthCollector:
    """Background thread that polls psutil and records bandwidth deltas."""

    def __init__(self, resolver: DomainResolver) -> None:
        self.resolver = resolver

        # Latest live stats — read by the API (thread-safe via GIL for reads)
        self.live: LiveSnapshot = LiveSnapshot()

        # Previous IO counter baselines for delta computation
        self._sys_prev: Optional[psutil._common.snetio] = None
        self._proc_prev: dict[int, tuple[int, int]] = {}  # pid -> (write_bytes, read_bytes)

        # Thread control
        self._running = False
        self._thread: Optional[threading.Thread] = None

        # Cached exclusion list (refreshed every 30 poll cycles to avoid DB spam)
        self._excluded: set[str] = set()
        self._excluded_refresh_counter = 0

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def start(self) -> None:
        """Start the collector in a background daemon thread."""
        if self._running:
            logger.warning("Collector already running")
            return

        self._running = True
        self._thread = threading.Thread(
            target=self._run_loop, daemon=True, name="bandwidth-collector"
        )
        self._thread.start()
        logger.info(
            "Collector started (poll interval: %ds, platform: %s)",
            config.POLL_INTERVAL, config.PLATFORM,
        )

    def stop(self) -> None:
        """Signal the collector to stop and wait for it."""
        self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=config.POLL_INTERVAL + 2)
        logger.info("Collector stopped")

    @property
    def is_running(self) -> bool:
        return self._running and (self._thread is not None and self._thread.is_alive())

    # ------------------------------------------------------------------
    # Main Loop
    # ------------------------------------------------------------------

    def _run_loop(self) -> None:
        """Polling loop that runs until stop() is called."""
        # Take the initial baseline
        try:
            self._sys_prev = psutil.net_io_counters()
        except Exception as e:
            logger.error("Cannot read system net IO counters: %s", e)
            self._running = False
            return

        self._take_process_baseline()
        self._excluded = db.get_excluded_apps()

        logger.info("Baseline captured — entering poll loop")

        # Run an initial purge of old data on startup
        try:
            db.purge_old_data()
        except Exception as e:
            logger.warning("Initial data purge failed: %s", e)

        while self._running:
            time.sleep(config.POLL_INTERVAL)
            try:
                self._tick()
            except Exception as e:
                logger.error("Collection tick error: %s", e, exc_info=True)

    def _tick(self) -> None:
        """Single collection cycle."""
        timestamp = datetime.utcnow().isoformat()

        # Refresh exclusion list periodically
        self._excluded_refresh_counter += 1
        if self._excluded_refresh_counter >= 30:
            self._excluded = db.get_excluded_apps()
            self._excluded_refresh_counter = 0

        # ── System-wide bandwidth delta ───────────────────────────────
        sys_current = psutil.net_io_counters()
        sys_delta_sent = sys_current.bytes_sent - self._sys_prev.bytes_sent
        sys_delta_recv = sys_current.bytes_recv - self._sys_prev.bytes_recv
        self._sys_prev = sys_current

        # Update live snapshot
        self.live = LiveSnapshot(
            timestamp=timestamp,
            bytes_sent_per_sec=sys_delta_sent / config.POLL_INTERVAL,
            bytes_recv_per_sec=sys_delta_recv / config.POLL_INTERVAL,
            total_bytes_sent=sys_current.bytes_sent,
            total_bytes_recv=sys_current.bytes_recv,
        )

        snapshots: list[dict] = []
        connections_data: list[dict] = []
        new_proc_prev: dict[int, tuple[int, int]] = {}

        # Store system-wide delta as a special "_system_total_" entry
        if sys_delta_sent > 0 or sys_delta_recv > 0:
            snapshots.append({
                "timestamp": timestamp,
                "pid": 0,
                "process_name": "_system_total_",
                "bytes_sent": sys_delta_sent,
                "bytes_recv": sys_delta_recv,
            })

        # ── Per-process collection ────────────────────────────────────
        for proc in psutil.process_iter(["pid", "name"]):
            try:
                pid = proc.info["pid"]
                name = proc.info["name"] or f"pid-{pid}"

                # Skip excluded apps
                if name in self._excluded:
                    continue

                # --- Per-process IO counters (includes disk on some platforms) ---
                try:
                    io = proc.io_counters()
                    current = (io.write_bytes, io.read_bytes)
                    new_proc_prev[pid] = current

                    if pid in self._proc_prev:
                        prev = self._proc_prev[pid]
                        delta_sent = max(0, current[0] - prev[0])
                        delta_recv = max(0, current[1] - prev[1])

                        # Only record if there was actual activity
                        if delta_sent > 0 or delta_recv > 0:
                            snapshots.append({
                                "timestamp": timestamp,
                                "pid": pid,
                                "process_name": name,
                                "bytes_sent": delta_sent,
                                "bytes_recv": delta_recv,
                            })
                except (psutil.AccessDenied, AttributeError, NotImplementedError):
                    # io_counters() not available (e.g., macOS per-process)
                    # or access denied — skip per-process bandwidth for this one
                    pass

                # --- Active connections ---
                try:
                    conns = proc.net_connections(kind="inet")
                    for conn in conns:
                        if conn.raddr:
                            remote_ip = conn.raddr.ip
                            remote_port = conn.raddr.port
                            # Resolve hostname (async — returns cached or raw IP)
                            hostname = self.resolver.resolve(remote_ip)

                            connections_data.append({
                                "timestamp": timestamp,
                                "pid": pid,
                                "process_name": name,
                                "local_address": conn.laddr.ip if conn.laddr else None,
                                "local_port": conn.laddr.port if conn.laddr else None,
                                "remote_address": remote_ip,
                                "remote_port": remote_port,
                                "remote_hostname": hostname,
                                "status": conn.status if hasattr(conn, "status") else None,
                                "protocol": (
                                    "tcp" if conn.type == socket.SOCK_STREAM else "udp"
                                ),
                            })
                except (psutil.AccessDenied, psutil.NoSuchProcess):
                    # Some processes don't allow connection enumeration
                    pass

            except (psutil.NoSuchProcess, psutil.ZombieProcess):
                # Process vanished between iteration and access
                continue
            except psutil.AccessDenied:
                # System-protected process — skip entirely
                continue

        # Update process baseline
        self._proc_prev = new_proc_prev

        # Update live connection count
        self.live.active_connections = len(connections_data)

        # ── Batch write to database ───────────────────────────────────
        try:
            if snapshots:
                db.insert_bandwidth_snapshots(snapshots)
            if connections_data:
                db.insert_connections(connections_data)
        except Exception as e:
            logger.error("Database write failed: %s", e)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _take_process_baseline(self) -> None:
        """Snapshot current IO counters for all accessible processes."""
        for proc in psutil.process_iter(["pid", "name"]):
            try:
                io = proc.io_counters()
                self._proc_prev[proc.info["pid"]] = (io.write_bytes, io.read_bytes)
            except (psutil.NoSuchProcess, psutil.AccessDenied,
                    psutil.ZombieProcess, AttributeError, NotImplementedError):
                pass
        logger.info("Baseline captured for %d processes", len(self._proc_prev))
