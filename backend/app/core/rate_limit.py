"""Tiny in-memory sliding-window rate limiter (per process).

Good enough for one backend instance; with several instances you'd move this to Redis.
"""
import threading
import time
from collections import defaultdict, deque

from app.core.exceptions import RateLimitExceededError


class SlidingWindowLimiter:
    def __init__(self, limit: int, window_seconds: float) -> None:
        self.limit = limit
        self.window = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            hits = self._hits[key]
            while hits and now - hits[0] > self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                raise RateLimitExceededError("Too many questions. Please wait a minute and try again.")
            hits.append(now)
