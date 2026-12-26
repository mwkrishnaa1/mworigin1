import hashlib
import ipaddress
import secrets
import time
from collections import defaultdict, deque
from functools import lru_cache
from threading import Lock

from fastapi import Request
import redis

from app.core.config import settings
from app.core.errors import RateLimited, ServiceUnavailable

_REDIS_SLIDING_WINDOW = """
local cutoff = tonumber(ARGV[1]) - tonumber(ARGV[2])
redis.call("ZREMRANGEBYSCORE", KEYS[1], "-inf", cutoff)
local count = redis.call("ZCARD", KEYS[1])
if count >= tonumber(ARGV[3]) then
  local first = redis.call("ZRANGE", KEYS[1], 0, 0, "WITHSCORES")
  return {0, math.max(1, math.ceil((tonumber(first[2]) + tonumber(ARGV[2]) - tonumber(ARGV[1])) / 1000))}
end
redis.call("ZADD", KEYS[1], ARGV[1], ARGV[4])
redis.call("PEXPIRE", KEYS[1], ARGV[2])
return {1, 0}
"""


@lru_cache(maxsize=2)
def _redis_client(url: str):
    import redis

    return redis.Redis.from_url(
        url,
        socket_connect_timeout=2,
        socket_timeout=2,
        decode_responses=True,
    )


class SlidingWindowLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str, limit: int, window_seconds: int) -> None:
        if not settings.rate_limit_enabled:
            return
        if settings.redis_url:
            self._check_redis(key, limit, window_seconds)
            return
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                retry_after = max(1, int(window_seconds - (now - bucket[0])))
                raise RateLimited(
                    f"Too many requests. Try again in {retry_after} seconds."
                )
            bucket.append(now)

    @staticmethod
    def _check_redis(key: str, limit: int, window_seconds: int) -> None:
        redis_key = "mw:rate:" + hashlib.sha256(key.encode()).hexdigest()
        now_ms = int(time.time() * 1000)
        try:
            result = _redis_client(settings.redis_url).eval(
                _REDIS_SLIDING_WINDOW,
                1,
                redis_key,
                now_ms,
                window_seconds * 1000,
                limit,
                f"{now_ms}:{secrets.token_hex(8)}",
            )
        except redis.exceptions.RedisError as exc:
            raise ServiceUnavailable("Rate limiting is temporarily unavailable") from exc
        if not result[0]:
            raise RateLimited(f"Too many requests. Try again in {result[1]} seconds.")

limiter = SlidingWindowLimiter()


def client_key(request: Request, scope: str) -> str:
    peer = request.client.host if request.client else ""
    try:
        peer_address = ipaddress.ip_address(peer)
    except ValueError:
        peer_address = None
    client_address = peer_address
    trusted_networks = settings.trusted_proxy_networks
    peer_is_trusted = bool(
        peer_address
        and any(peer_address.version == network.version and peer_address in network for network in trusted_networks)
    )
    forwarded = request.headers.get("X-Forwarded-For", "")
    if peer_is_trusted and forwarded:
        try:
            forwarded_addresses = [ipaddress.ip_address(item.strip()) for item in forwarded.split(",")]
        except ValueError:
            forwarded_addresses = []
        if forwarded_addresses:
            chain = [*reversed(forwarded_addresses), peer_address]
            client_address = next(
                (
                    address
                    for address in chain
                    if not any(
                        address.version == network.version and address in network
                        for network in trusted_networks
                    )
                ),
                forwarded_addresses[0],
            )
    ip = str(client_address) if client_address else "unknown"
    return f"{scope}:{ip}"


def limit_auth(request: Request) -> None:
    limiter.check(client_key(request, "auth"), settings.rate_limit_auth_per_minute, 60)


def limit_enquiry(request: Request) -> None:
    limiter.check(client_key(request, "enquiry"), settings.rate_limit_enquiry_per_hour, 3600)
