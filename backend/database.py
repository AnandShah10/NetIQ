"""
SQLite database layer for NetStat.

Handles schema initialization, CRUD operations for all tables,
and aggregation queries for the API.  Uses WAL mode for concurrent
read/write access (collector writes while the API reads).
"""

import sqlite3
import logging
import threading
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from . import config

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Thread-local connections — each thread gets its own sqlite3.Connection
# because sqlite3 objects are not thread-safe by default.
# ---------------------------------------------------------------------------
_local = threading.local()


def _get_connection() -> sqlite3.Connection:
    """Return a thread-local SQLite connection, creating it if needed."""
    if not hasattr(_local, "conn") or _local.conn is None:
        config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(config.DB_PATH), timeout=10)
        conn.execute("PRAGMA journal_mode=WAL")       # concurrent readers + 1 writer
        conn.execute("PRAGMA synchronous=NORMAL")      # good balance of safety vs speed
        conn.execute("PRAGMA cache_size=-8000")         # 8 MB page cache
        conn.row_factory = sqlite3.Row                  # access columns by name
        _local.conn = conn
    return _local.conn


# ═══════════════════════════════════════════════════════════════════════════
# Schema Initialization
# ═══════════════════════════════════════════════════════════════════════════

_SCHEMA_SQL = """
-- Per-process bandwidth deltas recorded every poll interval
CREATE TABLE IF NOT EXISTS bandwidth_snapshots (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp   TEXT    NOT NULL,
    pid         INTEGER NOT NULL,
    process_name TEXT   NOT NULL,
    bytes_sent  INTEGER NOT NULL,
    bytes_recv  INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_bw_ts   ON bandwidth_snapshots(timestamp);
CREATE INDEX IF NOT EXISTS idx_bw_proc ON bandwidth_snapshots(process_name);

-- Active connections with resolved remote hostname
CREATE TABLE IF NOT EXISTS connections (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp       TEXT    NOT NULL,
    pid             INTEGER NOT NULL,
    process_name    TEXT    NOT NULL,
    local_address   TEXT,
    local_port      INTEGER,
    remote_address  TEXT,
    remote_port     INTEGER,
    remote_hostname TEXT,
    status          TEXT,
    protocol        TEXT    DEFAULT 'tcp'
);
CREATE INDEX IF NOT EXISTS idx_conn_ts       ON connections(timestamp);
CREATE INDEX IF NOT EXISTS idx_conn_proc     ON connections(process_name);
CREATE INDEX IF NOT EXISTS idx_conn_hostname ON connections(remote_hostname);

-- Persistent DNS resolution cache (survives restarts)
CREATE TABLE IF NOT EXISTS dns_cache (
    ip          TEXT PRIMARY KEY,
    hostname    TEXT NOT NULL,
    resolved_at TEXT NOT NULL
);

-- User-excluded processes (not tracked)
CREATE TABLE IF NOT EXISTS excluded_apps (
    process_name TEXT PRIMARY KEY
);
"""


def init_db() -> None:
    """Create all tables and indexes if they don't exist."""
    conn = _get_connection()
    conn.executescript(_SCHEMA_SQL)
    conn.commit()
    logger.info("Database initialized at %s", config.DB_PATH)


# ═══════════════════════════════════════════════════════════════════════════
# Bandwidth Snapshots
# ═══════════════════════════════════════════════════════════════════════════

def insert_bandwidth_snapshots(snapshots: list[dict]) -> None:
    """Batch-insert bandwidth delta records.

    Each dict must have: timestamp, pid, process_name, bytes_sent, bytes_recv.
    """
    if not snapshots:
        return
    conn = _get_connection()
    conn.executemany(
        """INSERT INTO bandwidth_snapshots
           (timestamp, pid, process_name, bytes_sent, bytes_recv)
           VALUES (:timestamp, :pid, :process_name, :bytes_sent, :bytes_recv)""",
        snapshots,
    )
    conn.commit()


def get_bandwidth_history(
    start: str,
    end: str,
    granularity: str = "minute",
    process_name: Optional[str] = None,
) -> list[dict]:
    """Return aggregated bandwidth over a time range.

    Args:
        start: ISO-8601 start time.
        end:   ISO-8601 end time.
        granularity: 'minute', 'hour', 'day', or 'month'.
        process_name: If given, filter to this process only.

    Returns:
        List of dicts with keys: period, total_sent, total_recv.
    """
    # SQLite strftime patterns for each granularity
    patterns = {
        "minute": "%Y-%m-%dT%H:%M",
        "hour":   "%Y-%m-%dT%H",
        "day":    "%Y-%m-%d",
        "month":  "%Y-%m",
    }
    fmt = patterns.get(granularity, patterns["hour"])

    conn = _get_connection()

    query = f"""
        SELECT strftime('{fmt}', timestamp) AS period,
               SUM(bytes_sent) AS total_sent,
               SUM(bytes_recv) AS total_recv
        FROM   bandwidth_snapshots
        WHERE  timestamp BETWEEN ? AND ?
               AND process_name != '_system_total_'
    """
    params: list = [start, end]

    if process_name:
        query += " AND process_name = ?"
        params.append(process_name)

    query += f" GROUP BY period ORDER BY period"

    rows = conn.execute(query, params).fetchall()
    return [dict(r) for r in rows]


def get_system_bandwidth_history(start: str, end: str, granularity: str = "minute") -> list[dict]:
    """Return system-wide (accurate) bandwidth history."""
    patterns = {
        "minute": "%Y-%m-%dT%H:%M",
        "hour":   "%Y-%m-%dT%H",
        "day":    "%Y-%m-%d",
        "month":  "%Y-%m",
    }
    fmt = patterns.get(granularity, patterns["hour"])
    conn = _get_connection()

    rows = conn.execute(
        f"""SELECT strftime('{fmt}', timestamp) AS period,
                   SUM(bytes_sent) AS total_sent,
                   SUM(bytes_recv) AS total_recv
            FROM   bandwidth_snapshots
            WHERE  timestamp BETWEEN ? AND ?
                   AND process_name = '_system_total_'
            GROUP BY period ORDER BY period""",
        [start, end],
    ).fetchall()
    return [dict(r) for r in rows]


# ═══════════════════════════════════════════════════════════════════════════
# Top Apps
# ═══════════════════════════════════════════════════════════════════════════

def get_top_apps(start: str, end: str, limit: int = 10) -> list[dict]:
    """Return the top N apps by total bandwidth in a time range."""
    conn = _get_connection()
    rows = conn.execute(
        """SELECT process_name,
                  SUM(bytes_sent) AS total_sent,
                  SUM(bytes_recv) AS total_recv,
                  SUM(bytes_sent) + SUM(bytes_recv) AS total_bytes
           FROM   bandwidth_snapshots
           WHERE  timestamp BETWEEN ? AND ?
                  AND process_name != '_system_total_'
           GROUP BY process_name
           ORDER BY total_bytes DESC
           LIMIT ?""",
        [start, end, limit],
    ).fetchall()
    return [dict(r) for r in rows]


def get_app_history(name: str, start: str, end: str, granularity: str = "hour") -> list[dict]:
    """Return bandwidth history for a specific application."""
    return get_bandwidth_history(start, end, granularity, process_name=name)


# ═══════════════════════════════════════════════════════════════════════════
# Connections & Domains
# ═══════════════════════════════════════════════════════════════════════════

def insert_connections(connections: list[dict]) -> None:
    """Batch-insert connection records."""
    if not connections:
        return
    conn = _get_connection()
    conn.executemany(
        """INSERT INTO connections
           (timestamp, pid, process_name, local_address, local_port,
            remote_address, remote_port, remote_hostname, status, protocol)
           VALUES (:timestamp, :pid, :process_name, :local_address, :local_port,
                   :remote_address, :remote_port, :remote_hostname, :status, :protocol)""",
        connections,
    )
    conn.commit()


def get_top_domains(start: str, end: str, limit: int = 20) -> list[dict]:
    """Return the most-contacted domains in a time range."""
    conn = _get_connection()
    rows = conn.execute(
        """SELECT remote_hostname,
                  COUNT(*)       AS connection_count,
                  COUNT(DISTINCT process_name) AS app_count,
                  GROUP_CONCAT(DISTINCT process_name) AS apps
           FROM   connections
           WHERE  timestamp BETWEEN ? AND ?
                  AND remote_hostname IS NOT NULL
                  AND remote_hostname != 'local'
                  AND remote_hostname != ''
           GROUP BY remote_hostname
           ORDER BY connection_count DESC
           LIMIT ?""",
        [start, end, limit],
    ).fetchall()
    return [dict(r) for r in rows]


def get_active_connections() -> list[dict]:
    """Return the most recent batch of connections (last poll cycle)."""
    conn = _get_connection()
    # Get the latest timestamp, then return all connections from that timestamp
    row = conn.execute(
        "SELECT MAX(timestamp) AS latest FROM connections"
    ).fetchone()

    if not row or not row["latest"]:
        return []

    latest = row["latest"]
    rows = conn.execute(
        """SELECT * FROM connections
           WHERE timestamp = ?
           ORDER BY process_name, remote_hostname""",
        [latest],
    ).fetchall()
    return [dict(r) for r in rows]


# ═══════════════════════════════════════════════════════════════════════════
# DNS Cache
# ═══════════════════════════════════════════════════════════════════════════

def get_dns_cache() -> list[tuple]:
    """Return all DNS cache entries as (ip, hostname, resolved_at) tuples."""
    conn = _get_connection()
    rows = conn.execute("SELECT ip, hostname, resolved_at FROM dns_cache").fetchall()
    return [(r["ip"], r["hostname"], r["resolved_at"]) for r in rows]


def cache_dns(ip: str, hostname: str, resolved_at: str) -> None:
    """Insert or update a DNS cache entry."""
    conn = _get_connection()
    conn.execute(
        """INSERT INTO dns_cache (ip, hostname, resolved_at)
           VALUES (?, ?, ?)
           ON CONFLICT(ip) DO UPDATE SET hostname=excluded.hostname,
                                          resolved_at=excluded.resolved_at""",
        [ip, hostname, resolved_at],
    )
    conn.commit()


# ═══════════════════════════════════════════════════════════════════════════
# Excluded Apps
# ═══════════════════════════════════════════════════════════════════════════

def get_excluded_apps() -> set[str]:
    """Return the set of process names excluded from tracking."""
    conn = _get_connection()
    rows = conn.execute("SELECT process_name FROM excluded_apps").fetchall()
    return {r["process_name"] for r in rows}


def add_excluded_app(process_name: str) -> None:
    """Add a process to the exclusion list."""
    conn = _get_connection()
    conn.execute(
        "INSERT OR IGNORE INTO excluded_apps (process_name) VALUES (?)",
        [process_name],
    )
    conn.commit()


def remove_excluded_app(process_name: str) -> bool:
    """Remove a process from the exclusion list. Returns True if it existed."""
    conn = _get_connection()
    cursor = conn.execute(
        "DELETE FROM excluded_apps WHERE process_name = ?", [process_name]
    )
    conn.commit()
    return cursor.rowcount > 0


# ═══════════════════════════════════════════════════════════════════════════
# Maintenance
# ═══════════════════════════════════════════════════════════════════════════

def purge_old_data(days: Optional[int] = None) -> int:
    """Delete data older than `days` days. Returns total rows deleted."""
    days = days or config.DATA_RETENTION_DAYS
    cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat()
    conn = _get_connection()

    total = 0
    for table in ("bandwidth_snapshots", "connections"):
        cursor = conn.execute(
            f"DELETE FROM {table} WHERE timestamp < ?", [cutoff]
        )
        total += cursor.rowcount

    # Purge stale DNS entries too
    dns_cutoff = (
        datetime.utcnow() - timedelta(hours=config.DNS_CACHE_TTL_HOURS * 2)
    ).isoformat()
    cursor = conn.execute(
        "DELETE FROM dns_cache WHERE resolved_at < ?", [dns_cutoff]
    )
    total += cursor.rowcount

    conn.commit()
    if total > 0:
        logger.info("Purged %d old records (cutoff: %s)", total, cutoff)
    return total


def get_db_stats() -> dict:
    """Return row counts for all tables — useful for diagnostics."""
    conn = _get_connection()
    stats = {}
    for table in ("bandwidth_snapshots", "connections", "dns_cache", "excluded_apps"):
        row = conn.execute(f"SELECT COUNT(*) AS cnt FROM {table}").fetchone()
        stats[table] = row["cnt"]
    stats["db_size_mb"] = round(config.DB_PATH.stat().st_size / (1024 * 1024), 2)
    return stats
