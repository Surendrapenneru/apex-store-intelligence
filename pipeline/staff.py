"""Staff detection via uniform color heuristic on upper-body crop."""

from __future__ import annotations

import numpy as np


def is_staff_uniform(frame: np.ndarray, bbox: tuple[int, int, int, int]) -> tuple[bool, float]:
    """
    Heuristic: staff wear dark purple/navy uniforms (Purplle brand proxy).
    Returns (is_staff, confidence).
    """
    x1, y1, x2, y2 = bbox
    h = max(y2 - y1, 1)
    upper = frame[y1 : y1 + int(h * 0.45), x1:x2]
    if upper.size == 0:
        return False, 0.5

    mean_bgr = upper.mean(axis=(0, 1))
    b, g, r = mean_bgr
    # Dark purple/navy: low brightness, blue/red dominant
    brightness = (r + g + b) / 3
    purple_score = (b + r) / 2 - g
    is_staff = brightness < 90 and purple_score > 15
    confidence = min(0.95, 0.55 + abs(purple_score) / 100)
    return is_staff, confidence if is_staff else 1.0 - confidence
