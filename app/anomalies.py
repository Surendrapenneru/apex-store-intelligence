from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import BILLING_ZONE, STALE_FEED_MINUTES
from app.database import DailyMetricSnapshot, EventRow
from app.models import Anomaly
from app.sessions import build_sessions, today_window
from app.metrics import compute_metrics
from app.time_utils import ensure_utc


def _seven_day_avg_conversion(db: Session, store_id: str) -> float | None:
    rows = db.scalars(
        select(DailyMetricSnapshot)
        .where(DailyMetricSnapshot.store_id == store_id)
        .order_by(DailyMetricSnapshot.metric_date.desc())
        .limit(7)
    ).all()
    if not rows:
        return None
    return sum(r.conversion_rate for r in rows) / len(rows)


def upsert_daily_snapshot(db: Session, store_id: str) -> None:
    """Persist today's conversion for rolling baseline."""
    metrics = compute_metrics(db, store_id)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    existing = db.scalar(
        select(DailyMetricSnapshot).where(
            DailyMetricSnapshot.store_id == store_id,
            DailyMetricSnapshot.metric_date == today,
        )
    )
    if existing:
        existing.conversion_rate = metrics.conversion_rate
        existing.unique_visitors = metrics.unique_visitors
    else:
        db.add(
            DailyMetricSnapshot(
                store_id=store_id,
                metric_date=today,
                conversion_rate=metrics.conversion_rate,
                unique_visitors=metrics.unique_visitors,
            )
        )
    db.commit()


def compute_anomalies(db: Session, store_id: str) -> list[Anomaly]:
    now = datetime.now(timezone.utc)
    anomalies: list[Anomaly] = []

    metrics = compute_metrics(db, store_id)
    if metrics.current_queue_depth >= 5:
        anomalies.append(
            Anomaly(
                anomaly_type="BILLING_QUEUE_SPIKE",
                severity="WARN" if metrics.current_queue_depth < 8 else "CRITICAL",
                store_id=store_id,
                zone_id=BILLING_ZONE,
                message=f"Billing queue depth is {metrics.current_queue_depth}",
                suggested_action="Open additional billing counter or deploy floor staff to queue",
                detected_at=now,
            )
        )

    baseline = _seven_day_avg_conversion(db, store_id)
    if baseline is not None and metrics.unique_visitors >= 5:
        drop = baseline - metrics.conversion_rate
        if drop >= 0.05:
            anomalies.append(
                Anomaly(
                    anomaly_type="CONVERSION_DROP",
                    severity="WARN" if drop < 0.15 else "CRITICAL",
                    store_id=store_id,
                    zone_id=None,
                    message=f"Conversion {metrics.conversion_rate:.2%} vs 7-day avg {baseline:.2%}",
                    suggested_action="Review staffing, queue flow, and in-store promotions",
                    detected_at=now,
                )
            )

    # Dead zone: no zone visits in last 30 minutes
    cutoff = now - timedelta(minutes=30)
    zone_ids = db.scalars(
        select(EventRow.zone_id.distinct()).where(
            EventRow.store_id == store_id,
            EventRow.zone_id.is_not(None),
            EventRow.event_type.in_(["ZONE_ENTER", "ZONE_DWELL"]),
        )
    ).all()

    for zone_id in zone_ids:
        last_visit = db.scalar(
            select(func.max(EventRow.timestamp)).where(
                EventRow.store_id == store_id,
                EventRow.zone_id == zone_id,
                EventRow.is_staff.is_(False),
            )
        )
        if last_visit and ensure_utc(last_visit) < cutoff:
            anomalies.append(
                Anomaly(
                    anomaly_type="DEAD_ZONE",
                    severity="INFO",
                    store_id=store_id,
                    zone_id=zone_id,
                    message=f"No customer visits in {zone_id} for 30+ minutes",
                    suggested_action="Check camera coverage or run targeted zone promotion",
                    detected_at=now,
                )
            )

    # Stale feed anomaly surfaced via health; include INFO if borderline
    last_event = db.scalar(
        select(func.max(EventRow.timestamp)).where(EventRow.store_id == store_id)
    )
    if last_event:
        lag_min = (now - ensure_utc(last_event)).total_seconds() / 60
        if lag_min > STALE_FEED_MINUTES:
            anomalies.append(
                Anomaly(
                    anomaly_type="STALE_FEED",
                    severity="CRITICAL",
                    store_id=store_id,
                    zone_id=None,
                    message=f"Last event {int(lag_min)} minutes ago",
                    suggested_action="Restart detection pipeline and verify camera ingest",
                    detected_at=now,
                )
            )

    upsert_daily_snapshot(db, store_id)
    return anomalies
