"""Small in-memory limiter. Used per IP for every API call, for login and register,
per account for login, and per user for uploads and analyses.
shortcut: counts live in one process, so use Redis or a proxy limit when running several workers."""

import time
from collections import defaultdict, deque

from fastapi import Request

from app.audit import client_ip
from app.config import settings
from app.errors import AppError

_hits: dict = defaultdict(deque)


def reset() -> None:
    _hits.clear()


def hit(bucket: str, key: str, max_hits: int | None = None, window: int | None = None) -> None:
    """Count one attempt. Raises 429 when the key has used up its allowance."""
    max_hits = settings.rate_limit_max if max_hits is None else max_hits
    window = settings.rate_limit_window if window is None else window
    now = time.monotonic()
    if len(_hits) > 20000:  # forget keys nobody has used lately
        for k in [k for k, q in _hits.items() if not q or now - q[-1] > 3600]:
            del _hits[k]
    q = _hits[(bucket, key)]
    while q and now - q[0] > window:
        q.popleft()
    if len(q) >= max_hits:
        raise AppError(429, "rate_limited", "Too many attempts. Wait a few minutes and try again.")
    q.append(now)


def limit(bucket: str):
    def check(request: Request) -> None:
        hit(bucket, client_ip(request))

    return check
