"""Quick smoke test for all API endpoints."""
import json
import urllib.request

BASE = "http://127.0.0.1:8000"

def get(path):
    r = urllib.request.urlopen(f"{BASE}{path}")
    return json.loads(r.read())

def fmt_bytes(b):
    for unit in ("B", "KB", "MB", "GB"):
        if abs(b) < 1024:
            return f"{b:.1f} {unit}"
        b /= 1024
    return f"{b:.1f} TB"

print("=" * 60)
print("  NetStat API Smoke Test")
print("=" * 60)

# 1. Status
d = get("/api/status")
print(f"\n[STATUS] Platform: {d['platform']}, Uptime: {d['uptime_seconds']:.0f}s")
print(f"  Collector running: {d['collector_running']}")
print(f"  DB rows: snapshots={d['db_stats']['bandwidth_snapshots']}, "
      f"connections={d['db_stats']['connections']}, "
      f"dns_cache={d['db_stats']['dns_cache']}")

# 2. Live stats
d = get("/api/stats/live")
print(f"\n[LIVE] Upload: {fmt_bytes(d['bytes_sent_per_sec'])}/s, "
      f"Download: {fmt_bytes(d['bytes_recv_per_sec'])}/s")
print(f"  Total sent: {fmt_bytes(d['total_bytes_sent'])}, "
      f"Total recv: {fmt_bytes(d['total_bytes_recv'])}")

# 3. Bandwidth history
d = get("/api/stats/history?granularity=minute")
print(f"\n[HISTORY] {len(d['data'])} data points (minute granularity)")
print(f"  Total sent: {fmt_bytes(d['total_sent'])}, "
      f"Total recv: {fmt_bytes(d['total_recv'])}")
if d["data"]:
    last = d["data"][-1]
    print(f"  Latest: {last['period']} -> up:{fmt_bytes(last['total_sent'])}, "
          f"dn:{fmt_bytes(last['total_recv'])}")

# 4. Top apps
d = get("/api/apps/top")
print(f"\n[TOP APPS] (last 24h)")
for i, app in enumerate(d["apps"][:10], 1):
    print(f"  {i:2d}. {app['process_name']:35s} "
          f"up:{fmt_bytes(app['total_sent']):>10s}  "
          f"dn:{fmt_bytes(app['total_recv']):>10s}")

# 5. Top domains
d = get("/api/domains/top")
print(f"\n[TOP DOMAINS] (last 24h)")
for i, dom in enumerate(d["domains"][:10], 1):
    print(f"  {i:2d}. {dom['remote_hostname']:50s} "
          f"conns:{dom['connection_count']:>4d}  "
          f"apps: {dom['apps']}")

# 6. Active connections
d = get("/api/connections/active")
print(f"\n[ACTIVE CONNECTIONS] {d['count']} total")
for c in d["connections"][:10]:
    print(f"  {c['process_name']:30s} -> {c['remote_hostname']}:{c['remote_port']} "
          f"({c['status']})")

# 7. Excluded apps
d = get("/api/excluded")
print(f"\n[EXCLUDED APPS] {d['excluded'] or '(none)'}")

print("\n" + "=" * 60)
print("  All endpoints OK!")
print("=" * 60)
