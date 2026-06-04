import csv
import logging
import uuid
from datetime import datetime, timezone

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger("store_intelligence")


class StructuredLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        trace_id = request.headers.get("X-Trace-Id", str(uuid.uuid4()))
        request.state.trace_id = trace_id
        started = datetime.now(timezone.utc)

        response = await call_next(request)

        latency_ms = int((datetime.now(timezone.utc) - started).total_seconds() * 1000)
        store_id = request.path_params.get("id", "-")
        event_count = getattr(request.state, "event_count", 0)

        logger.info(
            "request_completed",
            extra={
                "trace_id": trace_id,
                "store_id": store_id,
                "endpoint": request.url.path,
                "latency_ms": latency_ms,
                "event_count": event_count,
                "status_code": response.status_code,
            },
        )
        response.headers["X-Trace-Id"] = trace_id
        return response


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s trace_id=%(trace_id)s store_id=%(store_id)s "
        "endpoint=%(endpoint)s latency_ms=%(latency_ms)s event_count=%(event_count)s "
        "status_code=%(status_code)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )
