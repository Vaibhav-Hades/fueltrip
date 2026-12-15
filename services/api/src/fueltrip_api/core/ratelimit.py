"""In-process sliding-window rate limiter.

Clients are keyed by a salted hash of the IP that rotates daily, so raw IPs are never stored.
For multi-instance production this must move to a shared store (documented; depends on D8).
"""

from __future__ import annotations

import hashlib
import secrets
import time
from collections import deque
from datetime import UTC, datetime

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

_SALT = secrets.token_hex(16)


def client_key(ip: str) -> str:
    day = datetime.now(UTC).strftime("%Y-%m-%d")
    return hashlib.sha256(f"{_SALT}:{day}:{ip}".encode()).hexdigest()[:24]


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, per_minute: int) -> None:  # type: ignore[no-untyped-def]
        super().__init__(app)
        self.per_minute = per_minute
        self.hits: dict[str, deque[float]] = {}

    async def dispatch(self, request: Request, call_next) -> Response:  # type: ignore[no-untyped-def]
        if request.url.path.endswith("/health") or self.per_minute <= 0:
            return await call_next(request)
        key = client_key(request.client.host if request.client else "unknown")
        now = time.monotonic()
        q = self.hits.setdefault(key, deque())
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= self.per_minute:
            return JSONResponse(status_code=429, content={"error": {"code": "rate_limited"}},
                                headers={"Retry-After": "60"})
        q.append(now)
        if len(self.hits) > 50_000:  # bound memory
            self.hits.clear()
        return await call_next(request)
