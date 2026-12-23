import math
import threading
import time
from collections import deque
from collections.abc import Callable


class RateLimiter:
    """Small in-process sliding-window rate limiter."""

    def __init__(self, clock: Callable[[], float] = time.monotonic):
        self._clock = clock
        self._events: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def _active_events(self, key: str, now: float, window_seconds: int) -> deque[float]:
        events = self._events.get(key)
        if events is None:
            return deque()
        cutoff = now - window_seconds
        while events and events[0] <= cutoff:
            events.popleft()
        if not events:
            self._events.pop(key, None)
        return events

    def retry_after(self, key: str, limit: int, window_seconds: int) -> int:
        """Return seconds until another attempt is allowed, or 0 if allowed now."""
        with self._lock:
            now = self._clock()
            events = self._active_events(key, now, window_seconds)
            if len(events) < limit:
                return 0
            wait = window_seconds - (now - events[0])
            return max(1, math.ceil(wait))

    def record(self, key: str, window_seconds: int) -> None:
        with self._lock:
            now = self._clock()
            events = self._active_events(key, now, window_seconds)
            events.append(now)
            self._events[key] = events

    def acquire(self, key: str, limit: int, window_seconds: int) -> int:
        """Record an attempt if under the limit and return its retry-after value."""
        with self._lock:
            now = self._clock()
            events = self._active_events(key, now, window_seconds)
            if len(events) >= limit:
                wait = window_seconds - (now - events[0])
                return max(1, math.ceil(wait))
            events.append(now)
            self._events[key] = events
            return 0

    def clear(self) -> None:
        with self._lock:
            self._events.clear()


rate_limiter = RateLimiter()
