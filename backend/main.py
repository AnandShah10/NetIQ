"""
NetStat entry point.

Initializes the database, starts the bandwidth collector in a
background thread, and launches the FastAPI server via uvicorn.

Usage:
    python -m backend.main
    # or from the project root:
    python run.py
"""

import logging
import signal
import sys
import time
from datetime import datetime

import uvicorn

from . import config
from .api import create_app
from .collector import BandwidthCollector
from .database import init_db
from .domain_resolver import DomainResolver

# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------

def _setup_logging() -> None:
    """Configure root logger with console + file handlers."""
    config.LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

    fmt = logging.Formatter(
        "%(asctime)s [%(levelname)-7s] %(name)-20s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Console handler
    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(fmt)

    # File handler (rotating would be better, but keeping it simple for v1)
    file_handler = logging.FileHandler(str(config.LOG_FILE), encoding="utf-8")
    file_handler.setFormatter(fmt)

    root = logging.getLogger()
    root.setLevel(getattr(logging, config.LOG_LEVEL, logging.INFO))
    root.addHandler(console)
    root.addHandler(file_handler)


# ---------------------------------------------------------------------------
# Global references (accessed by API routes via get_collector())
# ---------------------------------------------------------------------------

_collector: BandwidthCollector | None = None
_resolver: DomainResolver | None = None
_start_time: datetime = datetime.utcnow()


def get_collector() -> BandwidthCollector | None:
    """Return the active collector instance (used by API routes)."""
    return _collector


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    global _collector, _resolver, _start_time

    _setup_logging()
    logger = logging.getLogger(__name__)

    logger.info("=" * 60)
    logger.info("  NetIQ — Internet Usage Tracker v0.1.0")
    logger.info("  Platform: %s", config.PLATFORM)
    logger.info("  Database: %s", config.DB_PATH)
    logger.info("  Poll interval: %ds", config.POLL_INTERVAL)
    logger.info("=" * 60)

    # 1. Initialize database
    init_db()

    # 2. Create domain resolver
    _resolver = DomainResolver()

    # 3. Start bandwidth collector
    _collector = BandwidthCollector(resolver=_resolver)
    _collector.start()

    _start_time = datetime.utcnow()

    # 4. Create FastAPI app
    app = create_app()

    # 5. Graceful shutdown handler (only in main thread)
    def _shutdown(signum, frame):
        logger.info("Shutdown signal received (%s)", signum)
        if _collector:
            _collector.stop()
        if _resolver:
            _resolver.shutdown()
        sys.exit(0)

    import threading
    if threading.current_thread() is threading.main_thread():
        signal.signal(signal.SIGINT, _shutdown)
        signal.signal(signal.SIGTERM, _shutdown)

    # 6. Start uvicorn
    logger.info("Starting API server on %s:%d", config.API_HOST, config.API_PORT)
    logger.info("Swagger docs: http://%s:%d/docs", config.API_HOST, config.API_PORT)

    try:
        uvicorn.run(
            app,
            host=config.API_HOST,
            port=config.API_PORT,
            log_level=config.LOG_LEVEL.lower(),
            access_log=False,  # we handle our own logging
        )
    finally:
        logger.info("Shutting down...")
        if _collector:
            _collector.stop()
        if _resolver:
            _resolver.shutdown()
        logger.info("Goodbye!")


if __name__ == "__main__":
    main()
