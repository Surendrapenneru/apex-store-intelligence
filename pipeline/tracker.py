"""Multi-object tracking with visitor session tokens."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field


@dataclass
class TrackState:
    track_id: int
    visitor_id: str
    last_cy: float
    zone_id: str | None = None
    dwell_frames: int = 0
    session_seq: int = 0
    is_staff: bool = False
    exited: bool = False
    zones_visited: set[str] = field(default_factory=set)


class VisitorTracker:
    """Assigns VIS_* tokens; handles re-entry after EXIT."""

    def __init__(self) -> None:
        self.tracks: dict[int, TrackState] = {}
        self.exited_visitors: dict[str, TrackState] = {}
        self._next_track = 1

    def assign_track(self, track_id: int | None, reid_match: str | None = None) -> TrackState:
        if track_id and track_id in self.tracks:
            return self.tracks[track_id]

        if reid_match and reid_match in self.exited_visitors:
            prior = self.exited_visitors.pop(reid_match)
            state = TrackState(
                track_id=track_id or self._next_track,
                visitor_id=prior.visitor_id,
                last_cy=prior.last_cy,
                session_seq=prior.session_seq,
            )
        else:
            state = TrackState(
                track_id=track_id or self._next_track,
                visitor_id=f"VIS_{uuid.uuid4().hex[:6]}",
                last_cy=0.0,
            )

        tid = state.track_id
        self.tracks[tid] = state
        self._next_track += 1
        return state

    def mark_exit(self, track_id: int) -> None:
        state = self.tracks.pop(track_id, None)
        if state:
            state.exited = True
            self.exited_visitors[state.visitor_id] = state
