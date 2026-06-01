"""
FastAPI REST API for NetStat.

All endpoints are prefixed with /api and serve JSON.
CORS is enabled for localhost origins so the frontend
(running on a different port) can connect.
"""

import logging
from datetime import datetime, timedelta
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pathlib import Path

from . import config
from . import database as db
from .models import (
    ActiveConnectionsResponse,
    AppUsage,
    BandwidthHistoryResponse,
    ConnectionRecord,
    DbStatsResponse,
    DomainUsage,
    ExcludedAppRequest,
    ExcludedAppsResponse,
    LiveStats,
    StatusResponse,
    TimeSeriesPoint,
    TopAppsResponse,
    TopDomainsResponse,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# App factory — called from main.py so the collector can be injected
# ---------------------------------------------------------------------------

def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    app = FastAPI(
        title="NetIQ API",
        description="Internet Usage Tracker — local bandwidth monitoring API",
        version="0.1.0",
        docs_url="/docs",      # Swagger UI at /docs
        redoc_url="/redoc",    # ReDoc at /redoc
    )

    # CORS — allow any localhost origin (Electron/Tauri dev servers)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:*",
            "http://127.0.0.1:*",
            "http://localhost:3000",
            "http://localhost:5173",
            "http://localhost:8080",
            "tauri://localhost",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Register route groups
    _register_routes(app)

    # Serve static frontend files
    import sys
    
    if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
        # Running as compiled PyInstaller executable
        frontend_dist = Path(sys._MEIPASS) / "frontend" / "dist"
    else:
        # Running from source
        frontend_dist = Path(__file__).parent.parent / "frontend" / "dist"
        
    if frontend_dist.exists():
        app.mount("/assets", StaticFiles(directory=str(frontend_dist / "assets")), name="assets")
        
        @app.get("/")
        async def serve_index():
            return FileResponse(str(frontend_dist / "index.html"))
    else:
        logger.warning("Frontend dist folder not found at %s", frontend_dist)

    return app


# ---------------------------------------------------------------------------
# Route definitions
# ---------------------------------------------------------------------------

def _register_routes(app: FastAPI) -> None:
    """Register all API endpoints on the FastAPI app."""

    # ── Helper: default time range ────────────────────────────────────
    def _default_range(
        start: Optional[str], end: Optional[str]
    ) -> tuple[str, str]:
        """If start/end aren't provided, default to the last 24 hours."""
        if not end:
            end = datetime.utcnow().isoformat()
        if not start:
            start = (datetime.utcnow() - timedelta(hours=24)).isoformat()
        return start, end

    # ── Live Stats ────────────────────────────────────────────────────

    @app.get("/api/stats/live", response_model=LiveStats, tags=["Stats"])
    async def live_stats():
        """Real-time bandwidth — updated every poll cycle, no DB hit."""
        from .main import get_collector   # deferred import to avoid circular
        collector = get_collector()

        if collector is None or not collector.is_running:
            raise HTTPException(503, "Collector is not running")

        snap = collector.live
        return LiveStats(
            timestamp=snap.timestamp or datetime.utcnow().isoformat(),
            bytes_sent_per_sec=snap.bytes_sent_per_sec,
            bytes_recv_per_sec=snap.bytes_recv_per_sec,
            total_bytes_sent=snap.total_bytes_sent,
            total_bytes_recv=snap.total_bytes_recv,
            active_connections=snap.active_connections,
        )

    # ── Bandwidth History ─────────────────────────────────────────────

    @app.get("/api/stats/history", response_model=BandwidthHistoryResponse, tags=["Stats"])
    async def bandwidth_history(
        start: Optional[str] = Query(None, description="ISO-8601 start time"),
        end: Optional[str] = Query(None, description="ISO-8601 end time"),
        granularity: str = Query("hour", description="minute|hour|day|month"),
    ):
        """Aggregated system bandwidth over a time range."""
        start, end = _default_range(start, end)
        data = db.get_system_bandwidth_history(start, end, granularity)
        points = [TimeSeriesPoint(**d) for d in data]

        return BandwidthHistoryResponse(
            start=start,
            end=end,
            granularity=granularity,
            data=points,
            total_sent=sum(p.total_sent for p in points),
            total_recv=sum(p.total_recv for p in points),
        )

    # ── Top Apps ──────────────────────────────────────────────────────

    @app.get("/api/apps/top", response_model=TopAppsResponse, tags=["Apps"])
    async def top_apps(
        start: Optional[str] = Query(None),
        end: Optional[str] = Query(None),
        limit: int = Query(10, ge=1, le=100),
    ):
        """Top N applications by total bandwidth."""
        start, end = _default_range(start, end)
        data = db.get_top_apps(start, end, limit)
        return TopAppsResponse(
            start=start,
            end=end,
            apps=[AppUsage(**d) for d in data],
        )

    # ── App-specific History ──────────────────────────────────────────

    @app.get("/api/apps/{name}/history", response_model=BandwidthHistoryResponse, tags=["Apps"])
    async def app_history(
        name: str,
        start: Optional[str] = Query(None),
        end: Optional[str] = Query(None),
        granularity: str = Query("hour"),
    ):
        """Bandwidth history for a specific application."""
        start, end = _default_range(start, end)
        data = db.get_app_history(name, start, end, granularity)
        points = [TimeSeriesPoint(**d) for d in data]

        return BandwidthHistoryResponse(
            start=start,
            end=end,
            granularity=granularity,
            data=points,
            total_sent=sum(p.total_sent for p in points),
            total_recv=sum(p.total_recv for p in points),
        )

    # ── Top Domains ───────────────────────────────────────────────────

    @app.get("/api/domains/top", response_model=TopDomainsResponse, tags=["Domains"])
    async def top_domains(
        start: Optional[str] = Query(None),
        end: Optional[str] = Query(None),
        limit: int = Query(20, ge=1, le=200),
    ):
        """Most-contacted remote domains by connection frequency."""
        start, end = _default_range(start, end)
        data = db.get_top_domains(start, end, limit)
        return TopDomainsResponse(
            start=start,
            end=end,
            domains=[DomainUsage(**d) for d in data],
        )

    # ── Active Connections ────────────────────────────────────────────

    @app.get("/api/connections/active", response_model=ActiveConnectionsResponse, tags=["Connections"])
    async def active_connections():
        """Currently active network connections (from the latest poll)."""
        data = db.get_active_connections()
        records = [ConnectionRecord(**d) for d in data]
        return ActiveConnectionsResponse(count=len(records), connections=records)

    # ── Excluded Apps ─────────────────────────────────────────────────

    @app.get("/api/excluded", response_model=ExcludedAppsResponse, tags=["Exclusions"])
    async def list_excluded():
        """List all processes excluded from tracking."""
        return ExcludedAppsResponse(excluded=sorted(db.get_excluded_apps()))

    @app.post("/api/excluded", response_model=ExcludedAppsResponse, tags=["Exclusions"])
    async def add_excluded(body: ExcludedAppRequest):
        """Add a process name to the exclusion list."""
        db.add_excluded_app(body.process_name)
        logger.info("Excluded app: %s", body.process_name)
        return ExcludedAppsResponse(excluded=sorted(db.get_excluded_apps()))

    @app.delete("/api/excluded/{name}", response_model=ExcludedAppsResponse, tags=["Exclusions"])
    async def remove_excluded(name: str):
        """Remove a process from the exclusion list."""
        if not db.remove_excluded_app(name):
            raise HTTPException(404, f"'{name}' was not in the exclusion list")
        logger.info("Un-excluded app: %s", name)
        return ExcludedAppsResponse(excluded=sorted(db.get_excluded_apps()))

    # ── Status / Diagnostics ──────────────────────────────────────────

    @app.get("/api/status", response_model=StatusResponse, tags=["System"])
    async def status():
        """API health check and diagnostics."""
        from .main import get_collector, _start_time

        collector = get_collector()
        stats = db.get_db_stats()

        return StatusResponse(
            status="ok",
            version="0.1.0",
            platform=config.PLATFORM,
            uptime_seconds=(datetime.utcnow() - _start_time).total_seconds(),
            collector_running=collector.is_running if collector else False,
            db_stats=DbStatsResponse(**stats),
        )

    # ── Data Management ───────────────────────────────────────────────

    @app.post("/api/maintenance/purge", tags=["System"])
    async def purge_data(days: int = Query(None, description="Purge data older than N days")):
        """Manually trigger data purge."""
        deleted = db.purge_old_data(days)
        return {"deleted_rows": deleted, "retention_days": days or config.DATA_RETENTION_DAYS}
