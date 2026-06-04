# Design Document — Apex Store Intelligence

## Overview

Apex Store Intelligence is a session-centric analytics platform that transforms anonymised CCTV footage into actionable retail metrics. The system follows an event-sourced architecture: the detection pipeline emits immutable behavioural events, the API ingests and deduplicates them, and analytics modules derive real-time metrics from visitor sessions rather than raw frame data.

## Architecture

```
CCTV Clips → pipeline/detect.py (YOLO + tracking)
          → JSONL events
          → POST /events/ingest (validate + dedupe)
          → SQLite (events + POS transactions)
          → metrics / funnel / heatmap / anomalies
          → /dashboard (live Web UI)
```

### Detection Layer

The pipeline processes each camera clip independently. Person detection uses YOLOv8 when available, with a motion-blob fallback for environments without GPU or model weights. ByteTrack-style track IDs are mapped to `VIS_*` visitor tokens. Entry/exit is detected via threshold crossing on the entry camera. Zone events are derived from polygon ROIs defined in `store_layout.json`. Staff are classified via uniform colour heuristics on the upper-body crop.

### Intelligence API

Events are stored in SQLite with WAL mode for concurrent reads during ingest. Analytics operate on **visitor sessions** built by replaying chronological events per store. Re-entry sessions are tracked separately and excluded from top-of-funnel counts to prevent inflation. Conversion is computed by correlating POS transactions with billing-zone presence within a 5-minute window.

### Anomaly Engine

Three rule-based detectors run on each `/anomalies` request:
- **BILLING_QUEUE_SPIKE** — queue depth ≥ 5
- **CONVERSION_DROP** — today's rate vs 7-day rolling average
- **DEAD_ZONE** — no zone visits for 30+ minutes

Daily metric snapshots are persisted to support the 7-day baseline without requiring a separate time-series database.

## Production Concerns

- Structured logging via middleware: `trace_id`, `store_id`, `endpoint`, `latency_ms`, `event_count`, `status_code`
- Idempotent ingest keyed on `event_id`
- Database errors return HTTP 503 with structured JSON (no stack traces)
- Health endpoint reports per-store last event timestamp and `STALE_FEED` warnings

## AI-Assisted Decisions

1. **SQLite over PostgreSQL:** An LLM initially suggested PostgreSQL for production scale. I overrode this choice because the challenge explicitly permits SQLite, it eliminates setup friction for reviewers, and at 5 stores with event batches the write volume is well within SQLite WAL limits. Docker Compose runs a single container with no external dependencies.

2. **Session replay vs materialised views:** AI suggested pre-computing funnel metrics on ingest. I chose on-demand session replay instead because it simplifies idempotent re-ingest (duplicate events don't corrupt aggregates) and keeps the ingest path fast. The trade-off is higher CPU on read — acceptable at this scale.

3. **Dual-path detection:** Cursor suggested YOLO-only. I added a motion fallback so the pipeline runs on any machine without downloading model weights, which helps during API-first development before clips are processed.

## Unique Design Choices

- **Apex Pulse dashboard** — built-in web UI at `/dashboard` with 3-second polling (Part E bonus)
- **Partial success ingest** — malformed events in a batch don't reject the entire batch
- **Confidence preservation** — low-confidence detections are emitted, not suppressed
