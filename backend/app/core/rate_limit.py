"""Thread-safe, sliding-window rate limiter for sensitive authentication endpoints."""
import asyncio
import time
from collections import defaultdict
from typing import Optional


class SlidingWindowRateLimiter:
    """
    In-memory sliding-window rate limiter.
    Tracks timestamps of attempts per key and prunes expired entries.
    """

    def __init__(self):
        self._records: dict[str, list[float]] = defaultdict(list)
        self._lock: Optional[asyncio.Lock] = None

    def _get_lock(self) -> asyncio.Lock:
        if self._lock is None:
            self._lock = asyncio.Lock()
        return self._lock

    async def is_allowed(
        self,
        key: str,
        max_attempts: int,
        window_seconds: int,
    ) -> tuple[bool, int]:
        """
        Evaluates whether an action is allowed for the given key.
        Returns a tuple of (is_allowed, remaining_attempts).
        """
        async with self._get_lock():
            now = time.monotonic()
            cutoff = now - window_seconds
            
            # Prune attempts older than the window
            attempts = [t for t in self._records[key] if t > cutoff]
            self._records[key] = attempts

            if len(attempts) >= max_attempts:
                return False, 0

            # Record this attempt
            attempts.append(now)
            remaining = max_attempts - len(attempts)
            return True, remaining

    async def reset(self, key: str) -> None:
        """Resets the attempt history for a key (e.g. on successful login)."""
        async with self._get_lock():
            if key in self._records:
                del self._records[key]

    async def clear_all(self) -> None:
        """Clear all rate limit tracking records."""
        async with self._get_lock():
            self._records.clear()


# Shared singleton instance
rate_limiter = SlidingWindowRateLimiter()
