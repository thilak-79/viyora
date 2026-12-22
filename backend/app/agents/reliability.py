"""Bounded retries for explicitly read-only service calls."""
import time
from collections.abc import Callable
from typing import TypeVar

import httpx

T = TypeVar("T")


def retry_read(call: Callable[[], T], attempts: int = 2) -> T:
    """Retry only transient transport/gateway errors, never validation or quota errors."""
    if not 1 <= attempts <= 2:
        raise ValueError("Read attempts must be 1 or 2")

    for attempt in range(attempts):
        try:
            return call()
        except (
            httpx.ConnectError,
            httpx.ConnectTimeout,
            httpx.ReadTimeout,
            httpx.HTTPStatusError,
        ) as exc:
            transient = not isinstance(exc, httpx.HTTPStatusError) or (
                exc.response.status_code in (502, 503, 504)
            )
            if not transient or attempt + 1 == attempts:
                raise
            time.sleep(0.25)

    raise RuntimeError("Unreachable retry state")
