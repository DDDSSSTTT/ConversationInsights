import time
from collections import deque
import asyncio


class InboundRateLimiter:
    """Async-safe sliding window rate limiter allowing up to `max_per_second` requests per second."""

    def __init__(self, max_per_second: int = 100):
        self.max_per_second = max_per_second
        self.timestamps = deque()
        self.lock = asyncio.Lock()

    async def allow_request(self):
        """
        Check if request is allowed under rate limit.
        Returns (allowed: bool, retry_after: int)
        Must be called with await in async context.
        """
        async with self.lock:
            now = time.time()
            cutoff = now - 1.0
            
            # Remove timestamps older than 1 second (sliding window)
            while self.timestamps and self.timestamps[0] < cutoff:
                self.timestamps.popleft()
            
            # Check if we've hit the limit
            if len(self.timestamps) >= self.max_per_second:
                # Calculate how long to wait
                oldest_timestamp = self.timestamps[0]
                retry_after = max(1, int(oldest_timestamp + 1.0 - now + 0.5))
                return False, retry_after
            
            # Allow request and record timestamp
            self.timestamps.append(now)
            return True, 0
