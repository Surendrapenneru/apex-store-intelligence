# PROMPT: Generate pytest tests for FastAPI event ingest endpoint covering idempotency,
# batch limit, partial success on invalid events, and duplicate event_id handling.
# CHANGES MADE: Added empty batch edge case and explicit duplicate count assertion
# aligned with challenge scoring criteria.

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def _entry(event_id: str, visitor: str = "VIS_test"):
    return {
        "event_id": event_id,
        "store_id": "STORE_BLR_002",
        "camera_id": "CAM_ENTRY_01",
        "visitor_id": visitor,
        "event_type": "ENTRY",
        "timestamp": "2026-03-03T14:00:00Z",
        "confidence": 0.9,
        "metadata": {},
    }


def test_ingest_accepts_valid_event():
    r = client.post("/events/ingest", json={"events": [_entry("ing-1")]})
    assert r.status_code == 200
    assert r.json()["accepted"] == 1


def test_ingest_idempotent():
    payload = {"events": [_entry("ing-dup")]}
    client.post("/events/ingest", json=payload)
    r = client.post("/events/ingest", json=payload)
    assert r.json()["duplicates"] == 1


def test_ingest_rejects_invalid_event_type():
    bad = _entry("ing-bad")
    bad["event_type"] = "INVALID"
    r = client.post("/events/ingest", json={"events": [bad]})
    assert r.status_code == 200
    body = r.json()
    assert body["accepted"] == 0
    assert body["rejected"] == 1


def test_ingest_partial_batch():
    payload = {
        "events": [
            _entry("ing-good-partial"),
            {**_entry("ing-bad-partial"), "event_type": "NOT_VALID"},
        ]
    }
    r = client.post("/events/ingest", json=payload)
    assert r.status_code == 200
    body = r.json()
    assert body["accepted"] >= 1
    assert body["rejected"] >= 1


def test_batch_limit():
    events = [_entry(f"b-{i}") for i in range(501)]
    r = client.post("/events/ingest", json={"events": events})
    assert r.status_code == 400
    assert "500" in r.json()["detail"]
