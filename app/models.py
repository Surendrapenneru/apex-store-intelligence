from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

EventType = Literal[
    "ENTRY",
    "EXIT",
    "ZONE_ENTER",
    "ZONE_EXIT",
    "ZONE_DWELL",
    "BILLING_QUEUE_JOIN",
    "BILLING_QUEUE_ABANDON",
    "REENTRY",
]

AnomalySeverity = Literal["INFO", "WARN", "CRITICAL"]


class EventMetadata(BaseModel):
    queue_depth: int | None = None
    sku_zone: str | None = None
    session_seq: int | None = None


class StoreEvent(BaseModel):
    event_id: str
    store_id: str
    camera_id: str
    visitor_id: str
    event_type: EventType
    timestamp: datetime
    zone_id: str | None = None
    dwell_ms: int = 0
    is_staff: bool = False
    confidence: float = Field(ge=0.0, le=1.0)
    metadata: EventMetadata = Field(default_factory=EventMetadata)

    @field_validator("timestamp", mode="before")
    @classmethod
    def parse_timestamp(cls, value: str | datetime) -> datetime:
        if isinstance(value, datetime):
            return value
        return datetime.fromisoformat(value.replace("Z", "+00:00"))


class IngestRequest(BaseModel):
    events: list[dict[str, Any]]


class IngestError(BaseModel):
    index: int
    event_id: str | None
    message: str


class IngestResponse(BaseModel):
    accepted: int
    duplicates: int
    rejected: int
    errors: list[IngestError]


class ZoneDwellMetric(BaseModel):
    zone_id: str
    avg_dwell_ms: float
    visit_count: int


class StoreMetrics(BaseModel):
    store_id: str
    window: str
    unique_visitors: int
    conversion_rate: float
    avg_dwell_per_zone: list[ZoneDwellMetric]
    current_queue_depth: int
    queue_abandonment_rate: float
    staff_events_excluded: int


class FunnelStage(BaseModel):
    stage: str
    count: int
    drop_off_pct: float | None = None


class StoreFunnel(BaseModel):
    store_id: str
    window: str
    stages: list[FunnelStage]
    total_sessions: int


class HeatmapZone(BaseModel):
    zone_id: str
    visit_frequency: float
    avg_dwell_ms: float
    intensity: float


class StoreHeatmap(BaseModel):
    store_id: str
    window: str
    zones: list[HeatmapZone]
    data_confidence: Literal["HIGH", "LOW"]


class Anomaly(BaseModel):
    anomaly_type: str
    severity: AnomalySeverity
    store_id: str
    zone_id: str | None = None
    message: str
    suggested_action: str
    detected_at: datetime


class StoreHealth(BaseModel):
    store_id: str
    last_event_at: datetime | None
    status: Literal["OK", "STALE_FEED"]


class HealthResponse(BaseModel):
    status: Literal["OK", "DEGRADED"]
    service: str
    stores: list[StoreHealth]
    warnings: list[str]
