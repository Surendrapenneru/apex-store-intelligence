# Engineering Choices — Apex Store Intelligence

## 1. Detection Model: YOLOv8n + Motion Fallback

### Options Considered
| Option | Pros | Cons |
|--------|------|------|
| YOLOv8n | Fast, good person detection, easy Ultralytics API | Needs model download, GPU helps |
| RT-DETR | Higher accuracy | Heavier, slower on CPU |
| MediaPipe | Lightweight | Weaker in crowded billing scenes |
| VLM (GPT-4V) | Could classify zones/staff | Expensive, slow per-frame, hard to batch |
| Motion blobs only | Zero dependencies | Poor group separation |

### What AI Suggested
Claude recommended YOLOv8 + ByteTrack as the default stack, with OSNet for cross-camera Re-ID.

### What I Chose and Why
**YOLOv8n + ByteTrack + motion fallback.** YOLOv8n balances speed and accuracy for 1080p/15fps CCTV. I deferred OSNet cross-camera Re-ID to a second phase — entry camera handles primary visitor counts, floor camera handles zones. The motion fallback ensures the pipeline runs during API development without GPU. Staff detection uses colour heuristics rather than a VLM because uniform colour is consistent in the footage and doesn't require per-frame API calls.

---

## 2. Event Schema Design

### Options Considered
| Option | Pros | Cons |
|--------|------|------|
| Flat event log (chosen) | Matches challenge schema, append-only, idempotent | Requires session replay for analytics |
| Session documents | Fast reads | Hard to update on re-ingest |
| Frame-level records | Maximum detail | Huge volume, wrong abstraction |

### What AI Suggested
AI proposed adding a `track_id` field and separate `SessionDocument` collection.

### What I Chose and Why
**Strict adherence to the challenge schema** with no extra top-level fields. `visitor_id` serves as the session key; `session_seq` in metadata provides ordering within a visit. `confidence` is always emitted (never suppressed). `metadata.queue_depth` is populated only for `BILLING_QUEUE_JOIN`. This keeps the detection output compatible with the provided `sample_events.jsonl` and scoring harness.

---

## 3. API Architecture: SQLite + Session Replay

### Options Considered
| Option | Pros | Cons |
|--------|------|------|
| SQLite + on-demand replay (chosen) | Zero setup, idempotent, portable | Read latency grows with events |
| PostgreSQL + materialised views | Fast reads at scale | Requires Docker DB, complex migrations |
| Redis stream + PostgreSQL | Real-time streaming | Over-engineered for 5 stores |
| In-memory only | Fastest dev | Not persistent, fails acceptance gate |

### What AI Suggested
AI recommended PostgreSQL with Redis for event buffering and pre-aggregated metric tables updated on ingest.

### What I Chose and Why
**SQLite with WAL mode and session replay on read.** The challenge FAQ explicitly allows SQLite. For 5 stores × 20-minute clips, event volume is manageable. Session replay guarantees funnel correctness after re-ingest — critical for idempotency testing. Daily snapshots are written during anomaly checks to build the 7-day conversion baseline without a separate analytics DB. Before submission, the same code runs inside Docker with the SQLite file mounted as a volume — no PostgreSQL installation required on the reviewer's machine.

---

## Alternatives to Docker & PostgreSQL

| Requirement | Our Alternative | Notes |
|-------------|----------------|-------|
| PostgreSQL | **SQLite** (built-in) | Explicitly allowed in challenge FAQ |
| Docker for dev | **`run_local.ps1`** | Full local development without Docker |
| Docker for submission | **Single-container compose** | Install Docker Desktop only before final submit |
