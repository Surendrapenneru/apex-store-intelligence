# Apex Store Intelligence

End-to-end retail analytics: **CCTV footage → behavioural events → live Intelligence API**.

Built for the Purplle Tech Challenge 2026 Round 2.

## What This Project Does

| Stage | Component | Output |
|-------|-----------|--------|
| 1 | Detection pipeline (`pipeline/`) | Structured JSONL events from CCTV |
| 2 | Event ingest (`POST /events/ingest`) | Validated, deduplicated storage |
| 3 | Intelligence API | Metrics, funnel, heatmap, anomalies |
| 4 | Live dashboard (`/dashboard`) | Real-time store metrics |

**North star:** Offline store conversion rate = purchasers ÷ unique visitors.

---

## Quick Start — NO Docker Required

```powershell
cd store-intelligence
.\run_local.ps1
```

In a second terminal:

```powershell
cd store-intelligence
.\.venv\Scripts\Activate.ps1
python scripts/ingest_sample.py
python data/assertions.py
```

Open **http://127.0.0.1:8000/dashboard** for the live dashboard.

---

## 5-Command Setup (Challenge Format)

```bash
git clone <your-repo-url> && cd store-intelligence
python -m venv .venv && .venv/Scripts/activate    # or source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
python scripts/ingest_sample.py
```

---

## Run Detection Pipeline on CCTV Clips

1. Copy challenge clips to `data/clips/STORE_XXX/CAM_YYY/*.mp4`
2. Replace `data/store_layout.json` with the official file
3. Run:

```powershell
python pipeline/detect.py --clips data/clips --output output/events.jsonl
python scripts/ingest_sample.py   # or POST output/events.jsonl to /events/ingest
```

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/events/ingest` | Ingest up to 500 events (idempotent) |
| GET | `/stores/{id}/metrics` | Visitors, conversion, dwell, queue |
| GET | `/stores/{id}/funnel` | Entry → Zone → Billing → Purchase |
| GET | `/stores/{id}/heatmap` | Zone intensity 0–100 |
| GET | `/stores/{id}/anomalies` | Queue spike, conversion drop, dead zones |
| GET | `/health` | Service health + stale feed warnings |
| GET | `/dashboard` | Live web dashboard |

Interactive docs: **http://127.0.0.1:8000/docs**

---

## Docker (Optional — for submission)

SQLite is embedded — **no PostgreSQL needed**.

Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) then:

```bash
docker compose up --build
```

---

## Tests

```powershell
pip install -r requirements.txt
pytest tests/ -v --cov=app --cov-report=term-missing
```

---

## Tech Stack

- **Python 3.11+**, FastAPI, Pydantic v2
- **SQLite** (WAL mode) — zero external DB setup
- **YOLOv8** + ByteTrack for detection (motion fallback if GPU/model unavailable)
- **OpenCV** for video processing
- **Docker Compose** single-container deployment

See `docs/DESIGN.md` and `docs/CHOICES.md` for architecture and decision rationale.
