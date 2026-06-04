from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.database import EventRow
from app.models import IngestError, IngestResponse, StoreEvent


def ingest_events(db: Session, raw_events: list[dict]) -> IngestResponse:
    accepted = 0
    duplicates = 0
    rejected = 0
    errors: list[IngestError] = []

    for index, raw in enumerate(raw_events):
        try:
            event = StoreEvent.model_validate(raw)
        except ValidationError as exc:
            rejected += 1
            errors.append(
                IngestError(
                    index=index,
                    event_id=raw.get("event_id") if isinstance(raw, dict) else None,
                    message=str(exc),
                )
            )
            continue

        try:
            existing = db.get(EventRow, event.event_id)
            if existing:
                duplicates += 1
                continue

            row = EventRow(
                event_id=event.event_id,
                store_id=event.store_id,
                camera_id=event.camera_id,
                visitor_id=event.visitor_id,
                event_type=event.event_type,
                timestamp=event.timestamp,
                zone_id=event.zone_id,
                dwell_ms=event.dwell_ms,
                is_staff=event.is_staff,
                confidence=event.confidence,
                queue_depth=event.metadata.queue_depth,
                sku_zone=event.metadata.sku_zone,
                session_seq=event.metadata.session_seq,
            )
            db.add(row)
            accepted += 1
        except Exception as exc:  # noqa: BLE001 - partial success contract
            rejected += 1
            errors.append(
                IngestError(
                    index=index,
                    event_id=getattr(event, "event_id", None),
                    message=str(exc),
                )
            )

    if accepted:
        db.commit()
    else:
        db.rollback()

    return IngestResponse(
        accepted=accepted,
        duplicates=duplicates,
        rejected=rejected,
        errors=errors,
    )
