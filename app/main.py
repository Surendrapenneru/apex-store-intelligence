from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.anomalies import compute_anomalies
from app.database import get_db, init_db
from app.funnel import compute_funnel
from app.health import compute_health
from app.heatmap import compute_heatmap
from app.ingestion import ingest_events
from app.logging_middleware import StructuredLoggingMiddleware, configure_logging
from app.metrics import compute_metrics
from app.models import (
    HealthResponse,
    IngestRequest,
    IngestResponse,
    StoreFunnel,
    StoreHeatmap,
    StoreMetrics,
)
from app.pos_loader import load_pos_transactions

STATIC_DIR = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    configure_logging()
    init_db()
    db = next(get_db())
    try:
        load_pos_transactions(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="Apex Store Intelligence API",
    description="Real-time offline retail analytics from CCTV behavioural events",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(StructuredLoggingMiddleware)


@app.exception_handler(SQLAlchemyError)
async def db_exception_handler(_request: Request, _exc: SQLAlchemyError):
    return JSONResponse(
        status_code=503,
        content={
            "error": "database_unavailable",
            "message": "Storage layer is temporarily unavailable. Retry shortly.",
        },
    )


@app.post("/events/ingest", response_model=IngestResponse)
def ingest(request: Request, payload: IngestRequest, db: Session = Depends(get_db)):
    request.state.event_count = len(payload.events)
    if len(payload.events) > 500:
        raise HTTPException(status_code=400, detail="Batch limit is 500 events")
    return ingest_events(db, payload.events)


@app.get("/stores/{store_id}/metrics", response_model=StoreMetrics)
def store_metrics(store_id: str, db: Session = Depends(get_db)):
    return compute_metrics(db, store_id)


@app.get("/stores/{store_id}/funnel", response_model=StoreFunnel)
def store_funnel(store_id: str, db: Session = Depends(get_db)):
    return compute_funnel(db, store_id)


@app.get("/stores/{store_id}/heatmap", response_model=StoreHeatmap)
def store_heatmap(store_id: str, db: Session = Depends(get_db)):
    return compute_heatmap(db, store_id)


@app.get("/stores/{store_id}/anomalies")
def store_anomalies(store_id: str, db: Session = Depends(get_db)):
    return {"store_id": store_id, "anomalies": compute_anomalies(db, store_id)}


@app.get("/health", response_model=HealthResponse)
def health(db: Session = Depends(get_db)):
    return compute_health(db)


@app.get("/dashboard")
def dashboard():
    page = STATIC_DIR / "dashboard.html"
    if not page.exists():
        raise HTTPException(status_code=404, detail="Dashboard not found")
    return FileResponse(page)
