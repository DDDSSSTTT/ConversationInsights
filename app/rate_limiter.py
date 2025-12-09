import time
from collections import deque


class InboundRateLimiter:
    """Simple per-process rate limiter allowing up to `max_per_second` requests per second."""

    def __init__(self, max_per_second: int = 100):
        self.max_per_second = max_per_second
        self.timestamps = deque()

    def allow_request(self):
        now = time.time()
        cutoff = now - 1.0
        while self.timestamps and self.timestamps[0] < cutoff:
            self.timestamps.popleft()
        if len(self.timestamps) >= self.max_per_second:
            retry_after = max(0, 1.0 - (now - self.timestamps[0]))
            return False, int(retry_after) + 1
        self.timestamps.append(now)
        return True, 0
