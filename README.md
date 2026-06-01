# NetIQ — Internet Usage Tracker

A cross-platform desktop application that monitors real-time and historical internet usage, tracks per-application bandwidth, and identifies which domains are being accessed.

## Features

- **System-wide bandwidth monitoring** — accurate upload/download tracking via `psutil`
- **Per-application breakdown** — see which apps consume the most data
- **Domain tracking** — reverse DNS resolution maps remote IPs to hostnames
- **Historical data** — SQLite-backed time-series data with configurable retention
- **REST API** — FastAPI-powered JSON API with Swagger docs
- **Privacy-first** — all data stored locally, no cloud sync

## Quick Start

### Prerequisites

- Python 3.10+
- pip

### Installation

```bash
# Navigate to the project directory
cd Desktop\NetIQ

# Create a virtual environment (recommended)
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux

# Install dependencies
pip install -r requirements.txt
```

### Running

To run from source:
```bash
python desktop.py
```

To build a standalone executable:
```bash
python build.py
```
The final standalone executable will be located at `dist/NetIQ.exe`.

Swagger docs are available at **http://127.0.0.1:8000/docs**.

### API Endpoints

| Method   | Endpoint                     | Description                                |
|----------|------------------------------|--------------------------------------------|
| `GET`    | `/api/stats/live`            | Real-time bandwidth (bytes/sec)            |
| `GET`    | `/api/stats/history`         | Aggregated bandwidth over time range       |
| `GET`    | `/api/apps/top`              | Top apps by total bandwidth                |
| `GET`    | `/api/apps/{name}/history`   | Bandwidth history for a specific app       |
| `GET`    | `/api/domains/top`           | Most-contacted domains                     |
| `GET`    | `/api/connections/active`    | Currently active connections               |
| `GET`    | `/api/excluded`              | List excluded apps                         |
| `POST`   | `/api/excluded`              | Add app to exclusion list                  |
| `DELETE` | `/api/excluded/{name}`       | Remove app from exclusion list             |
| `GET`    | `/api/status`                | Health check and diagnostics               |
| `POST`   | `/api/maintenance/purge`     | Manually purge old data                    |

### Configuration

All settings can be overridden via environment variables:

| Variable                  | Default   | Description                          |
|---------------------------|-----------|--------------------------------------|
| `NETSTAT_POLL_INTERVAL`   | `2`       | Seconds between data collection      |
| `NETSTAT_RETENTION_DAYS`  | `90`      | Days of data to retain               |
| `NETSTAT_DNS_TTL`         | `24`      | Hours to cache DNS resolutions       |
| `NETSTAT_API_HOST`        | `127.0.0.1` | API server bind address           |
| `NETSTAT_API_PORT`        | `8000`    | API server port                      |
| `NETSTAT_LOG_LEVEL`       | `INFO`    | Logging level                        |
| `NETSTAT_DATA_DIR`        | `./data`  | Directory for DB and log files       |

## Architecture

```
Collector (background thread)
    ├── psutil.net_io_counters()     → system-wide bandwidth
    ├── psutil.Process.io_counters() → per-process IO (approx.)
    ├── psutil.Process.connections() → active connections
    └── DomainResolver               → reverse DNS (cached)
            │
            ▼
        SQLite DB (WAL mode)
            │
            ▼
    FastAPI REST API (uvicorn)
            │
            ▼
    Frontend / curl / browser
```

## Platform Notes

| Feature                  | Windows | macOS | Linux |
|--------------------------|---------|-------|-------|
| System bandwidth         | ✅       | ✅     | ✅     |
| Per-process IO counters  | ✅ *     | ❌     | ✅ *   |
| Connection enumeration   | ✅       | ✅     | ✅     |
| Domain resolution        | ✅       | ✅     | ✅     |

\* Per-process IO counters include disk IO, not just network. This is a `psutil` limitation.

## License

This project is licensed under the **[MIT License](https://opensource.org/license/mit)** — free to use, modify, and distribute with attribution.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/license/mit)
