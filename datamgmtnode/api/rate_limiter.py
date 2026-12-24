import ipaddress
import time
import logging
from collections import defaultdict
from typing import Dict, Iterable, Tuple
import aiohttp.web

logger = logging.getLogger(__name__)


class RateLimiter:
    """
    Token bucket rate limiter for API endpoints.

    Implements per-IP rate limiting with configurable requests per second
    and burst capacity.
    """

    def __init__(
        self,
        requests_per_second: float = 10.0,
        burst_size: int = 20,
        trusted_proxies: Iterable[str] = (),
        max_buckets: int = 10000,
        cleanup_interval: int = 100,
    ):
        """
        Initialize rate limiter.

        Args:
            requests_per_second: Rate at which tokens are replenished
            burst_size: Maximum tokens (requests) that can be accumulated
            trusted_proxies: IPs or CIDRs whose forwarded headers are trusted
            max_buckets: Maximum number of per-IP buckets kept in memory
            cleanup_interval: Calls between stale bucket cleanups
        """
        self.requests_per_second = requests_per_second
        self.burst_size = burst_size
        self.trusted_proxies = [
            ipaddress.ip_network(proxy, strict=False) for proxy in trusted_proxies
        ]
        self.max_buckets = max_buckets
        self.cleanup_interval = cleanup_interval
        self._calls = 0
        # Dict mapping IP -> (tokens, last_update_time)
        self._buckets: Dict[str, Tuple[float, float]] = defaultdict(
            lambda: (float(burst_size), time.monotonic())
        )

    def _peer_ip(self, request: aiohttp.web.Request):
        transport = request.transport
        peername = transport.get_extra_info('peername') if transport else None
        if peername:
            return peername[0]
        return None

    def _is_trusted_proxy(self, peer_ip) -> bool:
        if not peer_ip:
            return False
        try:
            address = ipaddress.ip_address(peer_ip)
        except ValueError:
            return False
        return any(address in network for network in self.trusted_proxies)

    def _get_client_ip(self, request: aiohttp.web.Request) -> str:
        """Extract client IP from request, considering proxies."""
        peer_ip = self._peer_ip(request)
        if self._is_trusted_proxy(peer_ip):
            forwarded = request.headers.get('X-Forwarded-For')
            if forwarded:
                # Take the first IP in the chain (original client)
                first = forwarded.split(',')[0].strip()
                if first:
                    return first

            real_ip = request.headers.get('X-Real-IP')
            if real_ip:
                return real_ip.strip()

        return peer_ip or 'unknown'

    def is_allowed(self, request: aiohttp.web.Request) -> Tuple[bool, float]:
        """
        Check if request is allowed under rate limit.

        Returns:
            Tuple of (allowed: bool, retry_after: float seconds)
        """
        client_ip = self._get_client_ip(request)
        now = time.monotonic()

        self._calls += 1
        if self._calls % self.cleanup_interval == 0:
            self.cleanup_old_entries()

        if client_ip not in self._buckets and len(self._buckets) >= self.max_buckets:
            self.cleanup_old_entries()
            if len(self._buckets) >= self.max_buckets:
                logger.warning("Rate limiter bucket cap reached; denying new client")
                return False, 1.0 / self.requests_per_second

        tokens, last_update = self._buckets[client_ip]

        # Replenish tokens based on time elapsed
        time_passed = now - last_update
        tokens = min(self.burst_size, tokens + time_passed * self.requests_per_second)

        if tokens >= 1.0:
            # Allow request, consume one token
            self._buckets[client_ip] = (tokens - 1.0, now)
            return True, 0.0
        else:
            # Deny request, calculate retry time
            self._buckets[client_ip] = (tokens, now)
            retry_after = (1.0 - tokens) / self.requests_per_second
            return False, retry_after

    def cleanup_old_entries(self, max_age_seconds: float = 3600.0):
        """Remove entries that haven't been accessed recently."""
        now = time.monotonic()
        old_ips = [
            ip for ip, (_, last_update) in self._buckets.items()
            if now - last_update >= max_age_seconds
        ]
        for ip in old_ips:
            del self._buckets[ip]

        if old_ips:
            logger.debug(f"Cleaned up {len(old_ips)} stale rate limit entries")


def create_rate_limit_middleware(rate_limiter: RateLimiter):
    """
    Create an aiohttp middleware that enforces rate limiting.

    Args:
        rate_limiter: RateLimiter instance to use

    Returns:
        aiohttp middleware function
    """
    @aiohttp.web.middleware
    async def rate_limit_middleware(request: aiohttp.web.Request, handler):
        # Skip rate limiting for health check endpoints
        if request.path in ('/health', '/healthz', '/ready'):
            return await handler(request)

        allowed, retry_after = rate_limiter.is_allowed(request)

        if not allowed:
            logger.warning(
                f"Rate limit exceeded for {rate_limiter._get_client_ip(request)} "
                f"on {request.path}"
            )
            return aiohttp.web.json_response(
                {
                    'error': 'Rate limit exceeded',
                    'retry_after': round(retry_after, 2)
                },
                status=429,
                headers={'Retry-After': str(int(retry_after) + 1)}
            )

        return await handler(request)

    return rate_limit_middleware


# Default rate limiters for different API types
def create_internal_rate_limiter(trusted_proxies: Iterable[str] = ()) -> RateLimiter:
    """Create rate limiter for internal API (higher limits)."""
    return RateLimiter(
        requests_per_second=50.0, burst_size=100, trusted_proxies=trusted_proxies
    )


def create_external_rate_limiter(trusted_proxies: Iterable[str] = ()) -> RateLimiter:
    """Create rate limiter for external API (stricter limits)."""
    return RateLimiter(
        requests_per_second=10.0, burst_size=20, trusted_proxies=trusted_proxies
    )
