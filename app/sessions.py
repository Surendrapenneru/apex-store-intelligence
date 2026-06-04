from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import BILLING_ZONE, CONVERSION_WINDOW_SEC
from app.database import EventRow, PosTransactionRow
from app.time_utils import ensure_utc


@dataclass
class VisitorSession:
    visitor_id: str
    store_id: str
    started_at: datetime
    ended_at: datetime | None = None
    visited_zone: bool = False
    joined_billing_queue: bool = False
    converted: bool = False
    is_staff: bool = False
    is_reentry: bool = False
    zones: set[str] = field(default_factory=set)


def _customer_events(db: Session, store_id: str) -> list[EventRow]:
    stmt = (
        select(EventRow)
        .where(EventRow.store_id == store_id, EventRow.is_staff.is_(False))
        .order_by(EventRow.timestamp.asc())
    )
    return list(db.scalars(stmt).all())


def build_sessions(db: Session, store_id: str) -> list[VisitorSession]:
    """Build visitor sessions from chronological events."""
    events = _customer_events(db, store_id)
    pos_rows = list(
        db.scalars(
            select(PosTransactionRow)
            .where(PosTransactionRow.store_id == store_id)
            .order_by(PosTransactionRow.timestamp.asc())
        ).all()
    )

    sessions: list[VisitorSession] = []
    active: dict[str, VisitorSession] = {}
    exited_visitors: set[str] = set()

    for event in events:
        event.timestamp = ensure_utc(event.timestamp)
        if event.event_type == "ENTRY":
            if event.visitor_id in exited_visitors:
                session = VisitorSession(
                    visitor_id=event.visitor_id,
                    store_id=store_id,
                    started_at=event.timestamp,
                    is_reentry=True,
                )
                sessions.append(session)
                active[event.visitor_id] = session
            else:
                session = VisitorSession(
                    visitor_id=event.visitor_id,
                    store_id=store_id,
                    started_at=event.timestamp,
                )
                sessions.append(session)
                active[event.visitor_id] = session

        elif event.event_type == "REENTRY":
            session = VisitorSession(
                visitor_id=event.visitor_id,
                store_id=store_id,
                started_at=event.timestamp,
                is_reentry=True,
            )
            sessions.append(session)
            active[event.visitor_id] = session

        elif event.event_type in {"ZONE_ENTER", "ZONE_DWELL"} and event.zone_id:
            session = active.get(event.visitor_id)
            if session:
                session.visited_zone = True
                session.zones.add(event.zone_id)

        elif event.event_type == "BILLING_QUEUE_JOIN":
            session = active.get(event.visitor_id)
            if session:
                session.joined_billing_queue = True
                session.zones.add(BILLING_ZONE)

        elif event.event_type == "EXIT":
            session = active.pop(event.visitor_id, None)
            if session:
                session.ended_at = event.timestamp
                exited_visitors.add(event.visitor_id)

    # POS conversion: visitor in billing zone within 5 min before txn
    for session in sessions:
        if session.is_staff:
            continue
        for pos in pos_rows:
            pos_ts = ensure_utc(pos.timestamp)
            window_start = pos_ts - timedelta(seconds=CONVERSION_WINDOW_SEC)
            billing_events = [
                e
                for e in events
                if e.visitor_id == session.visitor_id
                and e.zone_id == BILLING_ZONE
                and window_start <= e.timestamp <= pos_ts
            ]
            if billing_events:
                session.converted = True
                break

    return sessions


def unique_visitor_count(sessions: list[VisitorSession]) -> int:
    """Count unique visitors; re-entries do not inflate unique count."""
    return len({s.visitor_id for s in sessions if not s.is_reentry})


def converted_count(sessions: list[VisitorSession]) -> int:
    return len({s.visitor_id for s in sessions if s.converted})


def today_window(db: Session | None = None, store_id: str | None = None) -> tuple[datetime, datetime]:
    """Business day window: calendar day of latest store event, else UTC today."""
    now = datetime.now(timezone.utc)
    if db is not None and store_id:
        last = db.scalar(
            select(func.max(EventRow.timestamp)).where(EventRow.store_id == store_id)
        )
        if last:
            now = ensure_utc(last)

    now = ensure_utc(now)
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    end = now.replace(hour=23, minute=59, second=59, microsecond=999999)
    return start, end
