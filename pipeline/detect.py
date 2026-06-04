"""
Main detection script: YOLOv8 person detection + ByteTrack + zone/staff heuristics.

Unique approach: dual-path detection — YOLO when available, motion-blob fallback otherwise.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np

from pipeline.emit import frame_to_timestamp, make_event
from pipeline.staff import is_staff_uniform
from pipeline.tracker import VisitorTracker
from pipeline.zones import crossed_entry_line, load_store_layout, zone_at_point

try:
    from ultralytics import YOLO

    HAS_YOLO = True
except ImportError:
    HAS_YOLO = False


ENTRY_LINE_Y = 0.55  # normalized vertical threshold for entry camera
DWELL_INTERVAL_SEC = 30
FPS_DEFAULT = 15


def detect_people_yolo(model, frame: np.ndarray) -> list[tuple[tuple[int, int, int, int], float]]:
    results = model(frame, classes=[0], verbose=False)[0]
    detections = []
    if results.boxes is None:
        return detections
    for box in results.boxes:
        x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
        conf = float(box.conf[0])
        detections.append(((x1, y1, x2, y2), conf))
    return detections


def detect_people_motion(frame: np.ndarray, bg) -> list[tuple[tuple[int, int, int, int], float]]:
    """Fallback when YOLO unavailable — motion blobs."""
    fg = bg.apply(frame)
    _, thresh = cv2.threshold(fg, 200, 255, cv2.THRESH_BINARY)
    contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    detections = []
    h, w = frame.shape[:2]
    for cnt in contours:
        area = cv2.contourArea(cnt)
        if area < 800:
            continue
        x, y, bw, bh = cv2.boundingRect(cnt)
        if bh < h * 0.08:
            continue
        detections.append(((x, y, x + bw, y + bh), min(0.85, area / 10000)))
    return detections


def process_clip(
    clip_path: Path,
    store_id: str,
    camera_id: str,
    clip_start: datetime,
    layout: dict,
    model=None,
) -> list:
    cap = cv2.VideoCapture(str(clip_path))
    fps = cap.get(cv2.CAP_PROP_FPS) or FPS_DEFAULT
    tracker = VisitorTracker()
    bg = cv2.createBackgroundSubtractorMOG2(history=500, varThreshold=50, detectShadows=False)
    events = []
    frame_idx = 0
    billing_queue = 0

    while True:
        ok, frame = cap.read()
        if not ok:
            break

        ts = frame_to_timestamp(clip_start, frame_idx, fps)
        h, w = frame.shape[:2]

        if model is not None:
            detections = detect_people_yolo(model, frame)
        else:
            detections = detect_people_motion(frame, bg)

        for idx, (bbox, conf) in enumerate(detections):
            x1, y1, x2, y2 = bbox
            cx = (x1 + x2) / 2 / w
            cy = (y1 + y2) / 2 / h

            staff_flag, staff_conf = is_staff_uniform(frame, bbox)
            state = tracker.assign_track(idx + 1)

            if staff_flag:
                state.is_staff = True

            # Entry camera logic
            if "ENTRY" in camera_id.upper():
                if crossed_entry_line(state.last_cy, cy, ENTRY_LINE_Y, "inbound"):
                    event_type = "REENTRY" if state.exited else "ENTRY"
                    state.session_seq += 1
                    events.append(
                        make_event(
                            store_id=store_id,
                            camera_id=camera_id,
                            visitor_id=state.visitor_id,
                            event_type=event_type,
                            timestamp=ts,
                            is_staff=state.is_staff,
                            confidence=min(conf, staff_conf),
                            session_seq=state.session_seq,
                        )
                    )
                elif crossed_entry_line(state.last_cy, cy, ENTRY_LINE_Y, "outbound"):
                    state.session_seq += 1
                    events.append(
                        make_event(
                            store_id=store_id,
                            camera_id=camera_id,
                            visitor_id=state.visitor_id,
                            event_type="EXIT",
                            timestamp=ts,
                            is_staff=state.is_staff,
                            confidence=conf,
                            session_seq=state.session_seq,
                        )
                    )
                    tracker.mark_exit(state.track_id)

            # Zone mapping for floor/billing cameras
            zone_id = zone_at_point(layout, store_id, camera_id, cx * w, cy * h)
            if zone_id and zone_id != state.zone_id:
                if state.zone_id:
                    state.session_seq += 1
                    events.append(
                        make_event(
                            store_id=store_id,
                            camera_id=camera_id,
                            visitor_id=state.visitor_id,
                            event_type="ZONE_EXIT",
                            timestamp=ts,
                            zone_id=state.zone_id,
                            is_staff=state.is_staff,
                            confidence=conf,
                            session_seq=state.session_seq,
                        )
                    )
                state.zone_id = zone_id
                state.zones_visited.add(zone_id)
                state.session_seq += 1
                events.append(
                    make_event(
                        store_id=store_id,
                        camera_id=camera_id,
                        visitor_id=state.visitor_id,
                        event_type="ZONE_ENTER",
                        timestamp=ts,
                        zone_id=zone_id,
                        is_staff=state.is_staff,
                        confidence=conf,
                        session_seq=state.session_seq,
                        sku_zone=zone_id,
                    )
                )

                if zone_id == "BILLING":
                    if billing_queue > 0:
                        state.session_seq += 1
                        events.append(
                            make_event(
                                store_id=store_id,
                                camera_id=camera_id,
                                visitor_id=state.visitor_id,
                                event_type="BILLING_QUEUE_JOIN",
                                timestamp=ts,
                                zone_id=zone_id,
                                is_staff=state.is_staff,
                                confidence=conf,
                                queue_depth=billing_queue,
                                session_seq=state.session_seq,
                            )
                        )
                    billing_queue += 1

            # Dwell ticks every 30s
            state.dwell_frames += 1
            if zone_id and state.dwell_frames >= int(fps * DWELL_INTERVAL_SEC):
                state.dwell_frames = 0
                state.session_seq += 1
                events.append(
                    make_event(
                        store_id=store_id,
                        camera_id=camera_id,
                        visitor_id=state.visitor_id,
                        event_type="ZONE_DWELL",
                        timestamp=ts,
                        zone_id=zone_id,
                        dwell_ms=DWELL_INTERVAL_SEC * 1000,
                        is_staff=state.is_staff,
                        confidence=conf,
                        session_seq=state.session_seq,
                        sku_zone=zone_id,
                    )
                )

            state.last_cy = cy

        frame_idx += 1

    cap.release()
    return events


def main() -> None:
    parser = argparse.ArgumentParser(description="Apex CCTV detection pipeline")
    parser.add_argument("--clips", type=Path, default=Path("data/clips"))
    parser.add_argument("--layout", type=Path, default=Path("data/store_layout.json"))
    parser.add_argument("--output", type=Path, default=Path("output/events.jsonl"))
    parser.add_argument("--model", type=str, default="yolov8n.pt")
    parser.add_argument("--no-yolo", action="store_true", help="Use motion fallback only")
    args = parser.parse_args()

    layout = load_store_layout(args.layout) if args.layout.exists() else {"stores": {}}
    model = None
    if HAS_YOLO and not args.no_yolo:
        model = YOLO(args.model)

    all_events = []
    if args.clips.exists():
        for clip in sorted(args.clips.rglob("*.mp4")):
            # Expected path: data/clips/STORE_XXX/CAM_YYY/clip.mp4
            parts = clip.parts
            store_id = next((p for p in parts if p.startswith("STORE_")), "STORE_BLR_002")
            camera_id = next((p for p in parts if p.startswith("CAM_")), "CAM_ENTRY_01")
            clip_start = datetime(2026, 3, 3, 14, 0, 0, tzinfo=timezone.utc)
            all_events.extend(process_clip(clip, store_id, camera_id, clip_start, layout, model))

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as handle:
        for event in all_events:
            payload = event.model_dump(mode="json")
            payload["timestamp"] = event.timestamp.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            handle.write(json.dumps(payload) + "\n")

    print(f"Wrote {len(all_events)} events to {args.output}")


if __name__ == "__main__":
    main()
