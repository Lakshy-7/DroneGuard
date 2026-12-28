"""Fixed-window rate limiter. Uses Redis when REDIS_URL is set, otherwise process memory."""
import threading
import time

from loguru import logger

from app.core.config import settings


class RateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, int] = {}
        self._lock = threading.Lock()
        self._redis = None
        if settings.REDIS_URL:
            try:
                import redis
                self._redis = redis.Redis.from_url(settings.REDIS_URL, socket_timeout=1)
                self._redis.ping()
                logger.info("Rate limiter using Redis")
            except Exception as exc:  # fall back rather than fail startup
                logger.warning("Redis unavailable ({}); using in-memory rate limiting", type(exc).__name__)
                self._redis = None

    def allow(self, key: str, limit: int, window: int = 60) -> bool:
        bucket = f"rl:{key}:{int(time.time() // window)}"
        if self._redis is not None:
            try:
                count = self._redis.incr(bucket)
                if count == 1:
                    self._redis.expire(bucket, window)
                return count <= limit
            except Exception:
                pass
        with self._lock:
            if len(self._hits) > 5000:
                self._hits.clear()
            self._hits[bucket] = self._hits.get(bucket, 0) + 1
            return self._hits[bucket] <= limit

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = RateLimiter()
