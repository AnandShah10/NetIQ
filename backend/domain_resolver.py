"""
Reverse DNS resolver with two-tier caching.

Tier 1: In-memory dict (instant, per-session)
Tier 2: SQLite dns_cache table (persistent across restarts)

Resolution runs in a ThreadPoolExecutor so that slow DNS lookups
never block the main collector loop.  Private/local IPs are
identified instantly without any network call.
"""

import ipaddress
import logging
import socket
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from typing import Optional

from . import config
from . import database as db

logger = logging.getLogger(__name__)


class DomainResolver:
    """Resolves remote IPs to hostnames with aggressive caching."""

    def __init__(self) -> None:
        # Tier 1: in-memory cache — {ip: (hostname, resolved_at)}
        self._cache: dict[str, tuple[str, datetime]] = {}

        # Thread pool for async DNS lookups
        self._executor = ThreadPoolExecutor(
            max_workers=config.DNS_RESOLVER_THREADS,
            thread_name_prefix="dns-resolver",
        )

        # IPs currently being resolved (avoid duplicate submissions)
        self._pending: set[str] = set()

        # TTL for cache entries
        self._ttl = timedelta(hours=config.DNS_CACHE_TTL_HOURS)

        # Load persistent cache from SQLite into memory
        self._load_persistent_cache()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def resolve(self, ip: str) -> str:
        """Resolve an IP address to a hostname.

        Returns immediately with:
          - "local" for private/loopback addresses
          - cached hostname if available
          - the raw IP string if resolution is pending (async)

        The resolved hostname will be available on the next call
        after the background DNS lookup completes.
        """
        # 1. Fast-path: private / loopback addresses
        if self._is_local(ip):
            return "local"

        # 2. Check in-memory cache (tier 1)
        cached = self._cache.get(ip)
        if cached:
            hostname, resolved_at = cached
            if datetime.utcnow() - resolved_at < self._ttl:
                return hostname
            # Expired — re-resolve in background
            del self._cache[ip]

        # 3. Submit async resolution if not already pending
        if ip not in self._pending:
            self._pending.add(ip)
            self._executor.submit(self._do_resolve, ip)

        # 4. Return raw IP for now — will be resolved on next cycle
        return ip

    def resolve_sync(self, ip: str) -> str:
        """Synchronously resolve an IP (blocking). Use sparingly."""
        if self._is_local(ip):
            return "local"

        cached = self._cache.get(ip)
        if cached:
            hostname, resolved_at = cached
            if datetime.utcnow() - resolved_at < self._ttl:
                return hostname

        return self._do_resolve(ip)

    def shutdown(self) -> None:
        """Clean up the thread pool."""
        self._executor.shutdown(wait=False, cancel_futures=True)
        logger.info("Domain resolver shut down")

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _load_persistent_cache(self) -> None:
        """Hydrate the memory cache from SQLite on startup."""
        try:
            entries = db.get_dns_cache()
            now = datetime.utcnow()
            loaded = 0
            for ip, hostname, resolved_at_str in entries:
                try:
                    resolved_at = datetime.fromisoformat(resolved_at_str)
                except ValueError:
                    continue
                if now - resolved_at < self._ttl:
                    self._cache[ip] = (hostname, resolved_at)
                    loaded += 1
            logger.info("Loaded %d DNS cache entries from database", loaded)
        except Exception as e:
            logger.warning("Could not load DNS cache: %s", e)

    def _do_resolve(self, ip: str) -> str:
        """Perform the actual reverse DNS lookup (called from thread pool).

        Updates both memory and persistent caches on completion.
        """
        hostname = ip  # fallback
        try:
            # Set a per-socket timeout to avoid hanging on unresponsive DNS
            old_timeout = socket.getdefaulttimeout()
            socket.setdefaulttimeout(config.DNS_TIMEOUT)
            try:
                result = socket.gethostbyaddr(ip)
                hostname = result[0]  # primary hostname
            finally:
                socket.setdefaulttimeout(old_timeout)

        except (socket.herror, socket.gaierror, OSError) as e:
            # DNS resolution failed — cache the IP itself to avoid retrying
            logger.debug("DNS lookup failed for %s: %s", ip, e)

        # Update caches
        now = datetime.utcnow()
        self._cache[ip] = (hostname, now)

        try:
            db.cache_dns(ip, hostname, now.isoformat())
        except Exception as e:
            logger.warning("Failed to persist DNS cache for %s: %s", ip, e)

        self._pending.discard(ip)
        return hostname

    @staticmethod
    def _is_local(ip: str) -> bool:
        """Check if an IP is private, loopback, or link-local."""
        try:
            addr = ipaddress.ip_address(ip)
            return (
                addr.is_private
                or addr.is_loopback
                or addr.is_link_local
                or addr.is_multicast
                or addr.is_reserved
            )
        except ValueError:
            # Not a valid IP (maybe already a hostname?) — treat as non-local
            return False
