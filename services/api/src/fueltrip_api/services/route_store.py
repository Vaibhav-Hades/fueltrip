"""Short-lived in-memory route store.

Routes are kept only long enough for the pump and estimate calls that follow (TTL from settings), are never
written to the database and never logged. This keeps distances server-computed (the client cannot supply a
straight-line distance) without creating trip-history records. Multi-instance hosting needs a shared cache (D8).
"""

from __future__ import annotations

import threading
import uuid

from cachetools import TTLCache

from fueltrip_api.providers.routing import Route


class RouteStore:
    def __init__(self, ttl_s: int, maxsize: int) -> None:
        self._cache: TTLCache[str, Route] = TTLCache(maxsize=maxsize, ttl=ttl_s)
        self._lock = threading.Lock()

    def put(self, route: Route) -> str:
        rid = uuid.uuid4().hex
        with self._lock:
            self._cache[rid] = route
        return rid

    def get(self, rid: str) -> Route | None:
        with self._lock:
            return self._cache.get(rid)
