"""Client identification, rate limiting and the in-memory session store.

State lives in this process, so run a single worker.
"""

import hmac
import time
import uuid
from collections.abc import Callable
from typing import Any

from fastapi import Request

Clock = Callable[[], float]


def client_ip(request: Request, trusted_hops: int) -> str:
    """Peer address, or the X-Forwarded-For entry added by our own outermost proxy.

    Entries further left are supplied by the client and can be forged.
    """
    forwarded = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]
    if trusted_hops and len(forwarded) >= trusted_hops:
        return forwarded[-trusted_hops]
    return request.client.host if request.client else "unknown"


def password_matches(given: str, expected: str) -> bool:
    return hmac.compare_digest(given.strip().encode(), expected.encode())


class RateLimiter:
    """Sliding-window limiter over several (limit, window_seconds) rules."""

    def __init__(self, rules: list[tuple[int, int]], clock: Clock = time.time) -> None:
        self._rules = rules
        self._clock = clock
        self._longest = max(window for _, window in rules)
        self._hits: dict[str, list[float]] = {}

    def _prune(self) -> None:
        cutoff = self._clock() - self._longest
        self._hits = {k: kept for k, v in self._hits.items() if (kept := [t for t in v if t > cutoff])}

    def exceeded(self, key: str) -> bool:
        self._prune()
        now, hits = self._clock(), self._hits.get(key, [])
        return any(sum(t > now - window for t in hits) >= limit for limit, window in self._rules)

    def hit(self, key: str) -> None:
        self._hits.setdefault(key, []).append(self._clock())

    def refund(self, key: str) -> None:
        if self._hits.get(key):
            self._hits[key].pop()


class SessionStore:
    def __init__(self, ttl: int, clock: Clock = time.time) -> None:
        self._ttl = ttl
        self._clock = clock
        self._items: dict[str, tuple[float, dict[str, Any]]] = {}

    def prune(self) -> None:
        cutoff = self._clock() - self._ttl
        self._items = {k: v for k, v in self._items.items() if v[0] > cutoff}

    def create(self, data: dict[str, Any]) -> str:
        self.prune()
        sid = uuid.uuid4().hex
        self._items[sid] = (self._clock(), data)
        return sid

    def take(self, sid: str) -> dict[str, Any] | None:
        """Remove and return a session, so two requests can never use it at once."""
        self.prune()
        item = self._items.pop(sid, None)
        return item[1] if item else None

    def restore(self, sid: str, data: dict[str, Any]) -> None:
        """Put a session back after a failed attempt so the user can retry."""
        self._items[sid] = (self._clock(), data)

    def __len__(self) -> int:
        return len(self._items)
