from sqlalchemy.orm import Session

from app.models import FunnelStage, StoreFunnel
from app.sessions import build_sessions, today_window, unique_visitor_count


def compute_funnel(db: Session, store_id: str) -> StoreFunnel:
    start, end = today_window(db, store_id)
    sessions = [s for s in build_sessions(db, store_id) if start <= s.started_at <= end]

    # Funnel uses session as unit; re-entries excluded from top-of-funnel count
    primary_sessions = [s for s in sessions if not s.is_reentry]
    total_sessions = unique_visitor_count(sessions)

    entry_count = len(primary_sessions)
    zone_count = len([s for s in primary_sessions if s.visited_zone])
    billing_count = len([s for s in primary_sessions if s.joined_billing_queue])
    purchase_count = len({s.visitor_id for s in primary_sessions if s.converted})

    def drop(current: int, previous: int) -> float | None:
        if previous == 0:
            return None
        return round(((previous - current) / previous) * 100, 2)

    stages = [
        FunnelStage(stage="Entry", count=entry_count, drop_off_pct=None),
        FunnelStage(stage="Zone Visit", count=zone_count, drop_off_pct=drop(zone_count, entry_count)),
        FunnelStage(
            stage="Billing Queue",
            count=billing_count,
            drop_off_pct=drop(billing_count, zone_count),
        ),
        FunnelStage(
            stage="Purchase",
            count=purchase_count,
            drop_off_pct=drop(purchase_count, billing_count),
        ),
    ]

    return StoreFunnel(
        store_id=store_id,
        window="today",
        stages=stages,
        total_sessions=total_sessions,
    )
