"""Event emission helpers for the detection pipeline."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from app.models import EventMetadata, StoreEvent


def make_event(
    *,
    store_id: str,
    camera_id: str,
    visitor_id: str,
    event_type: str,
    timestamp: datetime,
    zone_id: str | None = None,
    dwell_ms: int = 0,
    is_staff: bool = False,
    confidence: float = 0.9,
    queue_depth: int | None = None,
    sku_zone: str | None = None,
    session_seq: int | None = None,
) -> StoreEvent:
    return StoreEvent(
        event_id=str(uuid.uuid4()),
        store_id=store_id,
        camera_id=camera_id,
        visitor_id=visitor_id,
        event_type=event_type,  # type: ignore[arg-type]
        timestamp=timestamp,
        zone_id=zone_id,
        dwell_ms=dwell_ms,
        is_staff=is_staff,
        confidence=confidence,
        metadata=EventMetadata(
            queue_depth=queue_depth,
            sku_zone=sku_zone,
            session_seq=session_seq,
        ),
    )


def frame_to_timestamp(clip_start: datetime, frame_idx: int, fps: float) -> datetime:
    offset = timedelta(seconds=frame_idx / fps)
    return clip_start + offset


def events_to_jsonl(events: list[StoreEvent]) -> str:
    lines = []
    for event in events:
        payload = event.model_dump(mode="json")
        payload["timestamp"] = event.timestamp.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        import json

        lines.append(json.dumps(payload))
    return "\n".join(lines) + ("\n" if lines else "")
