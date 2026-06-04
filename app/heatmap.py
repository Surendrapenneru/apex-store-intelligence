from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import HEATMAP_MIN_SESSIONS
from app.database import EventRow
from app.models import HeatmapZone, StoreHeatmap
from app.sessions import build_sessions, today_window, unique_visitor_count


def _normalize(values: list[float]) -> list[float]:
    if not values:
        return []
    max_val = max(values) or 1.0
    return [round((v / max_val) * 100, 2) for v in values]


def compute_heatmap(db: Session, store_id: str) -> StoreHeatmap:
    start, end = today_window(db, store_id)
    sessions = build_sessions(db, store_id)
    session_count = unique_visitor_count([s for s in sessions if start <= s.started_at <= end])

    rows = db.execute(
        select(
            EventRow.zone_id,
            func.count().label("visits"),
            func.avg(EventRow.dwell_ms).label("avg_dwell"),
        )
        .where(
            EventRow.store_id == store_id,
            EventRow.is_staff.is_(False),
            EventRow.zone_id.is_not(None),
            EventRow.event_type.in_(["ZONE_ENTER", "ZONE_DWELL"]),
            EventRow.timestamp >= start,
            EventRow.timestamp <= end,
        )
        .group_by(EventRow.zone_id)
    ).all()

    visit_counts = [float(r.visits or 0) for r in rows]
    normalized = _normalize(visit_counts)

    zones = [
        HeatmapZone(
            zone_id=row.zone_id,
            visit_frequency=float(row.visits or 0),
            avg_dwell_ms=float(row.avg_dwell or 0),
            intensity=normalized[idx],
        )
        for idx, row in enumerate(rows)
    ]

    return StoreHeatmap(
        store_id=store_id,
        window="today",
        zones=zones,
        data_confidence="HIGH" if session_count >= HEATMAP_MIN_SESSIONS else "LOW",
    )
