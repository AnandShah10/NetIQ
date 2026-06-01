"""
Configuration for the NetIQ backend.
All settings can be overridden via environment variables prefixed with NETIQ_.
"""

import os
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
# Project root is one level above this file's directory (backend/)
BASE_DIR = Path(__file__).resolve().parent.parent

# All persistent data (DB, logs) lives in a `data/` subdirectory
# If running as a frozen PyInstaller executable, use AppData to avoid data loss.
if getattr(sys, 'frozen', False):
    app_data = Path(os.environ.get("APPDATA", os.path.expanduser("~")))
    DATA_DIR = app_data / "NetIQ" / "data"
else:
    DATA_DIR = Path(os.environ.get("NETIQ_DATA_DIR", str(BASE_DIR / "data")))

DATA_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = DATA_DIR / "netiq.db"

# ---------------------------------------------------------------------------
# Collector
# ---------------------------------------------------------------------------
# How often (in seconds) the collector polls psutil for new data
POLL_INTERVAL = int(os.environ.get("NETIQ_POLL_INTERVAL", "2"))

# How many days of historical data to keep before auto-purging
DATA_RETENTION_DAYS = int(os.environ.get("NETIQ_RETENTION_DAYS", "90"))

# ---------------------------------------------------------------------------
# DNS Resolver
# ---------------------------------------------------------------------------
# Time-to-live for cached DNS entries (hours)
DNS_CACHE_TTL_HOURS = int(os.environ.get("NETIQ_DNS_TTL", "24"))

# Max threads for concurrent DNS resolution
DNS_RESOLVER_THREADS = int(os.environ.get("NETIQ_DNS_THREADS", "4"))

# Timeout in seconds for individual DNS lookups
DNS_TIMEOUT = float(os.environ.get("NETIQ_DNS_TIMEOUT", "2.0"))

# ---------------------------------------------------------------------------
# API Server
# ---------------------------------------------------------------------------
API_HOST = os.environ.get("NETIQ_API_HOST", "127.0.0.1")
API_PORT = int(os.environ.get("NETIQ_API_PORT", "8000"))

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
LOG_LEVEL = os.environ.get("NETIQ_LOG_LEVEL", "INFO")
LOG_FILE = DATA_DIR / "netiq.log"

# ---------------------------------------------------------------------------
# Platform detection
# ---------------------------------------------------------------------------
PLATFORM = sys.platform  # 'win32', 'darwin', 'linux'
IS_WINDOWS = PLATFORM == "win32"
IS_MACOS = PLATFORM == "darwin"
IS_LINUX = PLATFORM.startswith("linux")
