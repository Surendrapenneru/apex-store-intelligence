from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import STALE_FEED_MINUTES
from app.database import EventRow
from app.models import HealthResponse, StoreHealth
from app.time_utils import ensure_utc


def compute_health(db: Session) -> HealthResponse:
    now = datetime.now(timezone.utc)
    store_ids = db.scalars(select(EventRow.store_id.distinct())).all()

    stores: list[StoreHealth] = []
    warnings: list[str] = []

    for store_id in store_ids:
        last_event = db.scalar(
            select(func.max(EventRow.timestamp)).where(EventRow.store_id == store_id)
        )
        status = "OK"
        if last_event:
            lag_min = (now - ensure_utc(last_event)).total_seconds() / 60
            if lag_min > STALE_FEED_MINUTES:
                status = "STALE_FEED"
                warnings.append(f"{store_id}: feed stale ({int(lag_min)} min lag)")
        stores.append(
            StoreHealth(store_id=store_id, last_event_at=last_event, status=status)
        )

    overall = "DEGRADED" if warnings else "OK"
    return HealthResponse(
        status=overall,
        service="apex-store-intelligence",
        stores=stores,
        warnings=warnings,
    )
