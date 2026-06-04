"""Ingest sample_events.jsonl into the running API."""

import json
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "data" / "sample_events.jsonl"
BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"


def main() -> None:
    events = []
    with SAMPLE.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                events.append(json.loads(line))

    batch_size = 100
    for i in range(0, len(events), batch_size):
        batch = events[i : i + batch_size]
        r = httpx.post(f"{BASE}/events/ingest", json={"events": batch}, timeout=30)
        r.raise_for_status()
        print(r.json())

    print(f"Ingested {len(events)} events from {SAMPLE}")


if __name__ == "__main__":
    main()
