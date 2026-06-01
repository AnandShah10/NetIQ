"""
Pydantic models for the NetStat REST API.

These define the shape of every API response. Pydantic handles
serialization and validation automatically when returned from
FastAPI endpoints.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


# ═══════════════════════════════════════════════════════════════════════════
# Live Stats
# ═══════════════════════════════════════════════════════════════════════════

class LiveStats(BaseModel):
    """Real-time system-wide bandwidth snapshot."""
    timestamp: str
    bytes_sent_per_sec: float = Field(description="Upload speed in bytes/sec")
    bytes_recv_per_sec: float = Field(description="Download speed in bytes/sec")
    total_bytes_sent: int = Field(description="Cumulative bytes sent since boot")
    total_bytes_recv: int = Field(description="Cumulative bytes received since boot")
    active_connections: int = Field(description="Number of active network connections")


# ═══════════════════════════════════════════════════════════════════════════
# Bandwidth History
# ═══════════════════════════════════════════════════════════════════════════

class TimeSeriesPoint(BaseModel):
    """A single data point in a bandwidth time series."""
    period: str = Field(description="Time bucket label (ISO-8601 truncated)")
    total_sent: int = Field(description="Total bytes uploaded in this period")
    total_recv: int = Field(description="Total bytes downloaded in this period")


class BandwidthHistoryResponse(BaseModel):
    """Aggregated bandwidth over a time range."""
    start: str
    end: str
    granularity: str
    data: list[TimeSeriesPoint]
    total_sent: int = Field(description="Grand total sent across all periods")
    total_recv: int = Field(description="Grand total received across all periods")


# ═══════════════════════════════════════════════════════════════════════════
# App Usage
# ═══════════════════════════════════════════════════════════════════════════

class AppUsage(BaseModel):
    """Bandwidth usage summary for a single application."""
    process_name: str
    total_sent: int
    total_recv: int
    total_bytes: int


class TopAppsResponse(BaseModel):
    """Top N applications by bandwidth consumption."""
    start: str
    end: str
    apps: list[AppUsage]


# ═══════════════════════════════════════════════════════════════════════════
# Domain Usage
# ═══════════════════════════════════════════════════════════════════════════

class DomainUsage(BaseModel):
    """Usage summary for a single remote domain."""
    remote_hostname: str
    connection_count: int = Field(description="How many times this domain was connected to")
    app_count: int = Field(description="Number of distinct apps connecting to this domain")
    apps: str = Field(description="Comma-separated list of app names")


class TopDomainsResponse(BaseModel):
    """Top N domains by connection frequency."""
    start: str
    end: str
    domains: list[DomainUsage]


# ═══════════════════════════════════════════════════════════════════════════
# Active Connections
# ═══════════════════════════════════════════════════════════════════════════

class ConnectionRecord(BaseModel):
    """A single active network connection."""
    timestamp: str
    pid: int
    process_name: str
    local_address: Optional[str] = None
    local_port: Optional[int] = None
    remote_address: Optional[str] = None
    remote_port: Optional[int] = None
    remote_hostname: Optional[str] = None
    status: Optional[str] = None
    protocol: str = "tcp"


class ActiveConnectionsResponse(BaseModel):
    """Currently active network connections."""
    count: int
    connections: list[ConnectionRecord]


# ═══════════════════════════════════════════════════════════════════════════
# Excluded Apps
# ═══════════════════════════════════════════════════════════════════════════

class ExcludedAppRequest(BaseModel):
    """Request body for adding an app to the exclusion list."""
    process_name: str


class ExcludedAppsResponse(BaseModel):
    """List of excluded process names."""
    excluded: list[str]


# ═══════════════════════════════════════════════════════════════════════════
# Diagnostics
# ═══════════════════════════════════════════════════════════════════════════

class DbStatsResponse(BaseModel):
    """Database diagnostics."""
    bandwidth_snapshots: int
    connections: int
    dns_cache: int
    excluded_apps: int
    db_size_mb: float


class StatusResponse(BaseModel):
    """General API status."""
    status: str = "ok"
    version: str
    platform: str
    uptime_seconds: float
    collector_running: bool
    db_stats: DbStatsResponse
