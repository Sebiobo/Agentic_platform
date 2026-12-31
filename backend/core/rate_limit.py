"""Tiny stdlib fixed-window rate limiter (no external dependency).

shortcut: in-memory, single-process only; upgrade to a shared store (e.g.
Redis) when running multiple workers/processes.
"""

import math
import time

from fastapi import HTTPException, status

WINDOW_SECONDS = 60
DAY_SECONDS = 24 * 60 * 60
LOGIN_LIMIT = 10  # per IP per window
# Higher than the IP limit, so one computer cannot lock a user out.
LOGIN_EMAIL_LIMIT = 50  # per email per window
REGISTER_LIMIT = 5  # per IP per window
PLANNER_LIMIT = 5  # per user per window (LLM call)
BUILD_LIMIT = 10  # per user per window (build/edit creation)
PREVIEW_LIMIT = 10  # per user per window (preview start)
PREVIEW_STATUS_LIMIT = 60  # per user per window (preview read/stop)
# Per user per day. These bound AI costs and how fast one user fills the database.
PLANNER_DAILY_LIMIT = 50
PROJECT_DAILY_LIMIT = 20
MESSAGE_DAILY_LIMIT = 200


class RateLimiter:
    """Fixed-window counter; ``check`` raises HTTP 429 once the limit is hit."""

    def __init__(self, limit: int, window_seconds: int = WINDOW_SECONDS) -> None:
        self.limit = limit
        self.window_seconds = window_seconds
        self._hits: dict[str, tuple[float, int]] = {}

    def check(self, key: str) -> None:
        # No await between check and increment: safe within one event loop.
        now = time.monotonic()
        if len(self._hits) > 4096:
            self._hits = {
                k: v for k, v in self._hits.items() if now - v[0] < self.window_seconds
            }
        window_start, count = self._hits.get(key, (now, 0))
        if now - window_start >= self.window_seconds:
            window_start, count = now, 0
        if count >= self.limit:
            retry_after = max(1, math.ceil(self.window_seconds - (now - window_start)))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=(
                    "You've reached the daily limit. Try again tomorrow."
                    if self.window_seconds >= DAY_SECONDS
                    else "Too many requests"
                ),
                headers={"Retry-After": str(retry_after)},
            )
        self._hits[key] = (window_start, count + 1)


login_limiter = RateLimiter(LOGIN_LIMIT)
login_email_limiter = RateLimiter(LOGIN_EMAIL_LIMIT)
register_limiter = RateLimiter(REGISTER_LIMIT)
planner_limiter = RateLimiter(PLANNER_LIMIT)
build_limiter = RateLimiter(BUILD_LIMIT)
preview_limiter = RateLimiter(PREVIEW_LIMIT)
preview_status_limiter = RateLimiter(PREVIEW_STATUS_LIMIT)
planner_daily_limiter = RateLimiter(PLANNER_DAILY_LIMIT, DAY_SECONDS)
project_daily_limiter = RateLimiter(PROJECT_DAILY_LIMIT, DAY_SECONDS)
message_daily_limiter = RateLimiter(MESSAGE_DAILY_LIMIT, DAY_SECONDS)
