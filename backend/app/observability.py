"""Structured operational events; never include request bodies or credentials."""
import json
import logging
import sys
from datetime import datetime, timezone
from time import perf_counter
from uuid import uuid4

from fastapi import Request

logger = logging.getLogger("viyora.events")

_FIELDS = {
    "request_id", "run_id", "route", "method", "status", "duration_ms",
    "node", "outcome", "error_type", "planner",
}


class EventFormatter(logging.Formatter):
    def format(self, record):
        fields = getattr(record, "event_fields", {})
        return json.dumps({
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "event": record.getMessage(),
            **{key: value for key, value in fields.items() if key in _FIELDS},
        })


def configure_events():
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(EventFormatter())
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False


def event(name: str, **fields):
    logger.info(name, extra={"event_fields": fields})


async def request_observation(request: Request, call_next):
    # Generate, rather than trusting unvalidated caller-supplied request IDs.
    request_id = str(uuid4())
    start = perf_counter()
    status = 500

    try:
        response = await call_next(request)
        status = response.status_code
        response.headers["X-Request-ID"] = request_id
        if request.url.path.startswith("/api/v1/"):
            response.headers.setdefault("Cache-Control", "no-store")
            response.headers.setdefault("X-Content-Type-Options", "nosniff")
        return response
    finally:
        route = request.scope.get("route")
        event(
            "http_request",
            request_id=request_id,
            method=request.method,
            route=getattr(route, "path", "unmatched"),
            status=status,
            duration_ms=round((perf_counter() - start) * 1000, 2),
        )


def observed_node(name, function):
    def run(state):
        start = perf_counter()
        try:
            output = function(state)
        except Exception as exc:
            event(
                "workflow_node",
                run_id=state.get("run_id"),
                node=name,
                outcome="error",
                error_type=type(exc).__name__,
                duration_ms=round((perf_counter() - start) * 1000, 2),
            )
            raise

        duration = round((perf_counter() - start) * 1000, 2)
        timings = dict(state.get("node_timings_ms", {}))
        timings[name] = duration
        before = len(state.get("failures", []))
        after = len(output.get("failures", state.get("failures", [])))
        event(
            "workflow_node",
            run_id=state.get("run_id"),
            node=name,
            outcome="degraded" if after > before else "ok",
            duration_ms=duration,
        )
        return {**output, "node_timings_ms": timings}

    return run
