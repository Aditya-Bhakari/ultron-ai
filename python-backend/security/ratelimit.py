"""Lightweight in-memory sliding-window rate limiter."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque


class SlidingWindowRateLimiter:
    def __init__(self, limit_per_minute: int = 90) -> None:
        self.limit = limit_per_minute
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, client_key: str) -> tuple[bool, int]:
        now = time.monotonic()
        window_start = now - 60.0
        with self._lock:
            bucket = self._buckets[client_key]
            while bucket and bucket[0] < window_start:
                bucket.popleft()
            if len(bucket) >= self.limit:
                retry_after = max(1, int(60.0 - (now - bucket[0])))
                return False, retry_after
            bucket.append(now)
            # Opportunistic cleanup so memory stays tiny
            if len(self._buckets) > 256:
                stale = [k for k, v in self._buckets.items() if not v or v[-1] < window_start]
                for k in stale:
                    del self._buckets[k]
            return True, 0
