"""Zone mapping from store_layout.json camera ROIs."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass
class ZoneROI:
    zone_id: str
    polygon: np.ndarray  # Nx2 normalized or pixel coords


@dataclass
class CameraLayout:
    camera_id: str
    zones: list[ZoneROI]
    entry_line: tuple[tuple[float, float], tuple[float, float]] | None = None


def load_store_layout(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def point_in_polygon(x: float, y: float, polygon: np.ndarray) -> bool:
    """Ray casting algorithm."""
    n = len(polygon)
    inside = False
    j = n - 1
    for i in range(n):
        xi, yi = polygon[i]
        xj, yj = polygon[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi + 1e-9) + xi):
            inside = not inside
        j = i
    return inside


def zone_at_point(layout: dict, store_id: str, camera_id: str, x: float, y: float) -> str | None:
    store = layout.get("stores", {}).get(store_id, {})
    for camera in store.get("cameras", []):
        if camera["camera_id"] != camera_id:
            continue
        for zone in camera.get("zones", []):
            poly = np.array(zone.get("polygon", []), dtype=float)
            if len(poly) >= 3 and point_in_polygon(x, y, poly):
                return zone["zone_id"]
    return None


def crossed_entry_line(
    prev_y: float,
    curr_y: float,
    line_y: float,
    direction: str,
) -> bool:
    """Detect threshold crossing on entry camera (horizontal line heuristic)."""
    if direction == "inbound":
        return prev_y < line_y <= curr_y
    return prev_y > line_y >= curr_y
