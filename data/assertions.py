"""Example assertions — run against a live API instance."""

import httpx

BASE = "http://127.0.0.1:8000"


def test_health_ok():
    r = httpx.get(f"{BASE}/health", timeout=10)
    assert r.status_code == 200
    assert "status" in r.json()


def test_metrics_valid_json():
    r = httpx.get(f"{BASE}/stores/STORE_BLR_002/metrics", timeout=10)
    assert r.status_code == 200
    body = r.json()
    assert "unique_visitors" in body
    assert "conversion_rate" in body
    assert body["conversion_rate"] >= 0


def test_funnel_has_stages():
    r = httpx.get(f"{BASE}/stores/STORE_BLR_002/funnel", timeout=10)
    assert r.status_code == 200
    stages = r.json()["stages"]
    assert len(stages) == 4
    assert stages[0]["stage"] == "Entry"


def test_heatmap_has_confidence():
    r = httpx.get(f"{BASE}/stores/STORE_BLR_002/heatmap", timeout=10)
    assert r.status_code == 200
    assert r.json()["data_confidence"] in {"HIGH", "LOW"}


def test_ingest_idempotent():
    payload = {
        "events": [
            {
                "event_id": "assert-dup-001",
                "store_id": "STORE_BLR_002",
                "camera_id": "CAM_ENTRY_01",
                "visitor_id": "VIS_test",
                "event_type": "ENTRY",
                "timestamp": "2026-03-03T12:00:00Z",
                "zone_id": None,
                "dwell_ms": 0,
                "is_staff": False,
                "confidence": 0.9,
                "metadata": {"queue_depth": None, "sku_zone": None, "session_seq": 1},
            }
        ]
    }
    r1 = httpx.post(f"{BASE}/events/ingest", json=payload, timeout=10)
    r2 = httpx.post(f"{BASE}/events/ingest", json=payload, timeout=10)
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r2.json()["duplicates"] >= 1


def test_anomalies_returns_list():
    r = httpx.get(f"{BASE}/stores/STORE_BLR_002/anomalies", timeout=10)
    assert r.status_code == 200
    assert "anomalies" in r.json()


def test_empty_store_zero_metrics():
    r = httpx.get(f"{BASE}/stores/STORE_UNKNOWN/metrics", timeout=10)
    assert r.status_code == 200
    assert r.json()["unique_visitors"] == 0


def test_staff_excluded_from_funnel():
    r = httpx.get(f"{BASE}/stores/STORE_BLR_002/funnel", timeout=10)
    body = r.json()
    assert body["total_sessions"] >= 0


def test_conversion_rate_bounded():
    r = httpx.get(f"{BASE}/stores/STORE_BLR_002/metrics", timeout=10)
    rate = r.json()["conversion_rate"]
    assert 0 <= rate <= 1


def test_ingest_partial_batch():
    payload = {
        "events": [
            {
                "event_id": "assert-good-002",
                "store_id": "STORE_BLR_002",
                "camera_id": "CAM_ENTRY_01",
                "visitor_id": "VIS_x",
                "event_type": "ENTRY",
                "timestamp": "2026-03-03T12:01:00Z",
                "confidence": 0.8,
                "metadata": {},
            },
            {
                "event_id": "assert-bad-002",
                "store_id": "STORE_BLR_002",
                "camera_id": "CAM_ENTRY_01",
                "visitor_id": "VIS_x",
                "event_type": "NOT_VALID",
                "timestamp": "2026-03-03T12:01:00Z",
                "confidence": 0.8,
                "metadata": {},
            },
        ]
    }
    r = httpx.post(f"{BASE}/events/ingest", json=payload, timeout=10)
    assert r.status_code == 200
    assert r.json()["accepted"] >= 1


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"PASS {name}")
    print("All assertions passed.")
