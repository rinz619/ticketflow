"""Sliding-window rate limiting: per client plus a global cap that bounds API spend."""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import Request


class RateLimitError(Exception):
    pass


class RateLimiter:
    def __init__(self, per_client: int, global_limit: int, window: float = 60.0, max_clients: int = 5000):
        self.per_client = per_client
        self.global_limit = global_limit
        self.window = window
        self.max_clients = max_clients
        self._hits: dict[str, deque] = defaultdict(deque)
        self._global: deque = deque()
        self._lock = threading.Lock()

    def _prune(self, dq: deque, now: float) -> None:
        while dq and now - dq[0] > self.window:
            dq.popleft()

    def check(self, key: str, now: float | None = None) -> None:
        now = time.time() if now is None else now
        with self._lock:
            self._prune(self._global, now)
            if len(self._global) >= self.global_limit:
                raise RateLimitError("The demo is busy right now. Please try again shortly.")

            if len(self._hits) > self.max_clients:  # bound memory
                for k in [k for k, w in self._hits.items() if not w or now - w[-1] > self.window]:
                    del self._hits[k]

            dq = self._hits[key]
            self._prune(dq, now)
            if len(dq) >= self.per_client:
                raise RateLimitError("Rate limit reached. Please wait a minute.")
            dq.append(now)
            self._global.append(now)


def client_ip(request: Request) -> str:
    """Behind a proxy only the LAST X-Forwarded-For entry is trustworthy; earlier ones can be forged."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[-1].strip()[:64]
    return request.client.host if request.client else "unknown"
