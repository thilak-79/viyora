"""Supabase Auth validation and bounded single-process assessment rate limiting."""
from math import ceil
from threading import Lock
from time import monotonic
from uuid import UUID

import httpx
from fastapi import HTTPException

from app.config import Settings


def verified_supabase_user(settings: Settings, token: str) -> str:
    """Verify the token at the Auth server. Never trust client-supplied user IDs."""
    if not token or len(token) > 8192:
        raise HTTPException(401, "Invalid access token")

    try:
        response = httpx.get(
            settings.supabase_url.rstrip("/") + "/auth/v1/user",
            headers={
                "apikey": settings.supabase_publishable_key.get_secret_value(),
                "Authorization": f"Bearer {token}",
            },
            timeout=settings.auth_timeout_seconds,
            follow_redirects=False,
        )
    except httpx.RequestError:
        raise HTTPException(503, "Authentication temporarily unavailable") from None

    if response.status_code in (401, 403):
        raise HTTPException(401, "Invalid or expired access token")
    if response.status_code != 200:
        raise HTTPException(503, "Authentication temporarily unavailable")

    try:
        user = response.json()
        if user.get("is_anonymous") is True:
            raise HTTPException(401, "A signed-in account is required")
        return str(UUID(user["id"]))
    except (ValueError, KeyError, TypeError, AttributeError):
        raise HTTPException(503, "Authentication response was invalid") from None


class AssessmentLimiter:
    """Fixed-window limiter for a single API process; not a distributed quota."""

    def __init__(self, limit: int, window_seconds: int = 60, capacity: int = 10000):
        self.limit = limit
        self.window = window_seconds
        self.capacity = capacity
        self.entries = {}
        self.lock = Lock()

    def check(self, key: str):
        now = monotonic()

        with self.lock:
            self.entries = {
                k: value for k, value in self.entries.items()
                if value[0] > now
            }

            if key not in self.entries and len(self.entries) >= self.capacity:
                raise HTTPException(503, "Assessment service is busy")

            deadline, count = self.entries.get(key, (now + self.window, 0))
            if count >= self.limit:
                raise HTTPException(
                    429,
                    "Assessment request limit exceeded",
                    headers={"Retry-After": str(max(1, ceil(deadline - now)))},
                )
            self.entries[key] = (deadline, count + 1)
