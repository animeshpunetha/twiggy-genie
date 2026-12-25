"""Small in-memory rate limit for public endpoints. Enough for one server."""

import time
from collections import defaultdict, deque

from fastapi import Request

from app.errors import AppError, ErrorCode

WINDOW_SECONDS = 60


class RateLimit:
    """Use as a route dependency: Depends(RateLimit(20))."""

    def __init__(self, max_per_minute: int):
        self.max_per_minute = max_per_minute
        self.calls: dict[str, deque[float]] = defaultdict(deque)

    def __call__(self, request: Request) -> None:
        now = time.monotonic()
        calls = self.calls[request.client.host if request.client else "unknown"]
        while calls and calls[0] <= now - WINDOW_SECONDS:
            calls.popleft()
        if len(calls) >= self.max_per_minute:
            raise AppError(ErrorCode.RATE_LIMITED, "Too many requests. Try again in a minute.")
        calls.append(now)
