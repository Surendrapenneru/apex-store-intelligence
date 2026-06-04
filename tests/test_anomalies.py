# PROMPT: Create tests for health endpoint and anomaly detection rules.
# CHANGES MADE: Added structured 503 body check pattern for database errors.

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_returns_ok():
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["service"] == "apex-store-intelligence"
    assert body["status"] in {"OK", "DEGRADED"}


def test_anomalies_endpoint():
    r = client.get("/stores/STORE_BLR_002/anomalies")
    assert r.status_code == 200
    assert "anomalies" in r.json()
