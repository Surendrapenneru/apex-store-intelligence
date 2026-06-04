# PROMPT: Write pytest tests for store metrics endpoint including empty store,
# staff exclusion, and zero conversion rate when no purchases.
# CHANGES MADE: Added funnel re-entry dedup test and heatmap confidence flag test.

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def _post(event):
    return client.post("/events/ingest", json={"events": [event]})


def _base(eid, etype, visitor="VIS_m1", staff=False, zone=None):
    return {
        "event_id": eid,
        "store_id": "STORE_BLR_002",
        "camera_id": "CAM_ENTRY_01",
        "visitor_id": visitor,
        "event_type": etype,
        "timestamp": "2026-03-03T14:00:00Z",
        "zone_id": zone,
        "is_staff": staff,
        "confidence": 0.9,
        "metadata": {},
    }


def test_empty_store_metrics():
    r = client.get("/stores/STORE_EMPTY/metrics")
    assert r.status_code == 200
    assert r.json()["unique_visitors"] == 0
    assert r.json()["conversion_rate"] == 0.0


def test_staff_excluded_from_visitor_count():
    _post(_base("m1", "ENTRY", visitor="VIS_staff", staff=True))
    r = client.get("/stores/STORE_BLR_002/metrics")
    assert r.json()["unique_visitors"] == 0


def test_funnel_stages_present():
    _post(_base("m2", "ENTRY"))
    _post(_base("m3", "ZONE_ENTER", zone="SKINCARE"))
    r = client.get("/stores/STORE_BLR_002/funnel")
    stages = r.json()["stages"]
    assert stages[0]["count"] >= 1


def test_reentry_not_double_counted_in_funnel():
    visitor = "VIS_re"
    _post(_base("m4", "ENTRY", visitor=visitor))
    _post(_base("m5", "EXIT", visitor=visitor))
    _post(
        {
            **_base("m6", "REENTRY", visitor=visitor),
            "timestamp": "2026-03-03T15:00:00Z",
        }
    )
    funnel = client.get("/stores/STORE_BLR_002/funnel").json()
    assert funnel["stages"][0]["count"] == 1


def test_heatmap_low_confidence():
    r = client.get("/stores/STORE_BLR_002/heatmap")
    assert r.json()["data_confidence"] == "LOW"
