import asyncio
import time
from collections import deque
from collections.abc import Awaitable
from typing import cast

from redis.asyncio import Redis
from redis.exceptions import RedisError

from packages.core.config import get_settings

_INCREMENT = (
    "local n = redis.call('INCR', KEYS[1]); "
    "if n == 1 then redis.call('EXPIRE', KEYS[1], ARGV[1]); end; return n"
)


class RateLimiter:
    def __init__(self) -> None:
        self._settings = get_settings()
        self._redis: Redis = Redis.from_url(self._settings.redis_url, decode_responses=True)
        self._requests: dict[str, deque[float]] = {}
        self._lock = asyncio.Lock()

    async def allow(self, subject: str) -> tuple[bool, int]:
        window = self._settings.rate_limit_window_seconds
        try:
            command = self._redis.eval(
                _INCREMENT,
                1,
                f"omnimind:rate:{subject}",
                str(window),
            )
            count = int(await cast(Awaitable[str], command))
        except RedisError:
            if self._settings.environment != "development":
                raise RateLimitUnavailable from None
            return await self._allow_local(subject, window)
        return count <= self._settings.rate_limit_requests, window

    async def _allow_local(self, subject: str, window: int) -> tuple[bool, int]:
        now = time.monotonic()
        async with self._lock:
            bucket = self._requests.setdefault(subject, deque())
            while bucket and bucket[0] <= now - window:
                bucket.popleft()
            if len(bucket) >= self._settings.rate_limit_requests:
                return False, max(1, int(window - (now - bucket[0])))
            bucket.append(now)
            return True, window

    async def ready(self) -> bool:
        try:
            return bool(await self._redis.ping())
        except RedisError:
            return self._settings.environment == "development"

    async def close(self) -> None:
        await self._redis.aclose()


limiter = RateLimiter()


class RateLimitUnavailable(RuntimeError):
    pass
