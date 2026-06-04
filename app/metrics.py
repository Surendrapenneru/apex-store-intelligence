from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import BILLING_ZONE
from app.database import EventRow
from app.models import StoreMetrics, ZoneDwellMetric
from app.sessions import build_sessions, converted_count, today_window, unique_visitor_count


def compute_metrics(db: Session, store_id: str) -> StoreMetrics:
    start, end = today_window(db, store_id)
    sessions = [s for s in build_sessions(db, store_id) if start <= s.started_at <= end]

    unique_visitors = unique_visitor_count(sessions)
    converted = converted_count(sessions)
    conversion_rate = (converted / unique_visitors) if unique_visitors else 0.0

    dwell_rows = db.execute(
        select(EventRow.zone_id, func.avg(EventRow.dwell_ms), func.count())
        .where(
            EventRow.store_id == store_id,
            EventRow.is_staff.is_(False),
            EventRow.event_type == "ZONE_DWELL",
            EventRow.zone_id.is_not(None),
            EventRow.timestamp >= start,
            EventRow.timestamp <= end,
        )
        .group_by(EventRow.zone_id)
    ).all()

    avg_dwell_per_zone = [
        ZoneDwellMetric(
            zone_id=zone_id,
            avg_dwell_ms=float(avg or 0),
            visit_count=int(count or 0),
        )
        for zone_id, avg, count in dwell_rows
    ]

    latest_queue = db.scalar(
        select(EventRow.queue_depth)
        .where(
            EventRow.store_id == store_id,
            EventRow.event_type == "BILLING_QUEUE_JOIN",
            EventRow.queue_depth.is_not(None),
        )
        .order_by(EventRow.timestamp.desc())
        .limit(1)
    )
    current_queue_depth = int(latest_queue or 0)

    joins = db.scalar(
        select(func.count())
        .select_from(EventRow)
        .where(
            EventRow.store_id == store_id,
            EventRow.event_type == "BILLING_QUEUE_JOIN",
            EventRow.is_staff.is_(False),
            EventRow.timestamp >= start,
        )
    ) or 0

    abandons = db.scalar(
        select(func.count())
        .select_from(EventRow)
        .where(
            EventRow.store_id == store_id,
            EventRow.event_type == "BILLING_QUEUE_ABANDON",
            EventRow.is_staff.is_(False),
            EventRow.timestamp >= start,
        )
    ) or 0

    abandonment_rate = (abandons / joins) if joins else 0.0

    staff_excluded = db.scalar(
        select(func.count())
        .select_from(EventRow)
        .where(EventRow.store_id == store_id, EventRow.is_staff.is_(True))
    ) or 0

    return StoreMetrics(
        store_id=store_id,
        window="today",
        unique_visitors=unique_visitors,
        conversion_rate=round(conversion_rate, 4),
        avg_dwell_per_zone=avg_dwell_per_zone,
        current_queue_depth=current_queue_depth,
        queue_abandonment_rate=round(abandonment_rate, 4),
        staff_events_excluded=int(staff_excluded),
    )
