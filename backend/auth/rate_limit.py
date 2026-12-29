"""In-memory sliding-window rate limiter for sensitive authentication endpoints."""

from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass

from fastapi import HTTPException, status


@dataclass(frozen=True)
class RateLimitRule:
    max_requests: int
    window_seconds: int


class SlidingWindowRateLimiter:
    """Thread-safe per-key sliding-window rate limiter."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: dict[str, deque[float]] = {}

    def check(self, key: str, rule: RateLimitRule) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - rule.window_seconds
        with self._lock:
            bucket = self._hits.get(key)
            if bucket is None:
                bucket = deque()
                self._hits[key] = bucket

            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= rule.max_requests:
                retry_after = max(1, int(rule.window_seconds - (now - bucket[0])) + 1)
                return False, retry_after

            bucket.append(now)
            return True, 0

    def enforce(self, key: str, rule: RateLimitRule, message: str = "Too many requests. Please try again later.") -> None:
        allowed, retry_after = self.check(key, rule)
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=message,
                headers={"Retry-After": str(retry_after)},
            )

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


rate_limiter = SlidingWindowRateLimiter()

# Default conservative limits per endpoint scope
LIMIT_REGISTER = RateLimitRule(max_requests=5, window_seconds=300)
LIMIT_LOGIN_IP = RateLimitRule(max_requests=15, window_seconds=300)
LIMIT_LOGIN_EMAIL = RateLimitRule(max_requests=8, window_seconds=300)
LIMIT_REFRESH = RateLimitRule(max_requests=30, window_seconds=60)
LIMIT_FORGOT_PASSWORD = RateLimitRule(max_requests=5, window_seconds=900)
LIMIT_RESEND_VERIFY = RateLimitRule(max_requests=5, window_seconds=900)
LIMIT_RESET_PASSWORD = RateLimitRule(max_requests=10, window_seconds=900)
LIMIT_VERIFY_EMAIL = RateLimitRule(max_requests=15, window_seconds=300)
LIMIT_CHANGE_PASSWORD = RateLimitRule(max_requests=10, window_seconds=900)
