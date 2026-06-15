"""Operator track actions, marks, guard zones, and sensor tuning."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional, Set

from radar_c2.tracking.track_manager import TrackManager


@dataclass
class MarkPoint:
    mark_id: int
    label: str
    x_m: float
    y_m: float
    range_m: float
    azimuth_deg: float
    created_ts: str = ""


@dataclass
class GuardZone:
    zone_id: int
    center_x_m: float
    center_y_m: float
    radius_m: float
    label: str = "GUARD"


@dataclass
class OperatorState:
    marks: List[MarkPoint] = field(default_factory=list)
    guard_zones: List[GuardZone] = field(default_factory=list)
    hooked_track_id: Optional[int] = None
    dropped_ids: Set[int] = field(default_factory=set)
    held_ids: Set[int] = field(default_factory=set)
    tags: Dict[int, str] = field(default_factory=dict)
    sector_start_deg: float = 0.0
    sector_end_deg: float = 360.0
    stc_enabled: bool = True
    cfar_pfa: float = 1e-4
    track_init_m: int = 2
    track_init_n: int = 3
    mti_blind_speed_mps: float = 2.0
    asterix_udp_enabled: bool = False
    asterix_udp_host: str = "127.0.0.1"
    asterix_udp_port: int = 8600
    json_feed_enabled: bool = False
    webhook_url: str = ""
    operator_id: str = "OP1"
    operator_role: str = "controller"
    _next_mark_id: int = 1
    _next_zone_id: int = 1

    def reset(self) -> None:
        self.marks.clear()
        self.guard_zones.clear()
        self.hooked_track_id = None
        self.dropped_ids.clear()
        self.held_ids.clear()
        self.tags.clear()
        self._next_mark_id = 1
        self._next_zone_id = 1

    def tag_track(self, track_id: int, classification: str) -> None:
        c = classification.lower()
        if c not in ("friendly", "hostile", "unknown", "neutral"):
            raise ValueError("classification must be friendly|hostile|unknown|neutral")
        self.tags[track_id] = c

    def drop_track(self, track_id: int, tm: TrackManager) -> None:
        self.dropped_ids.add(track_id)
        tm.tracker.drop_track(track_id)
        self.tags.pop(track_id, None)
        self.held_ids.discard(track_id)
        if self.hooked_track_id == track_id:
            self.hooked_track_id = None

    def hold_track(self, track_id: int, held: bool = True) -> None:
        if held:
            self.held_ids.add(track_id)
        else:
            self.held_ids.discard(track_id)

    def hook_track(self, track_id: Optional[int]) -> None:
        self.hooked_track_id = track_id

    def init_track(self, range_m: float, azimuth_deg: float, tm: TrackManager) -> int:
        rad = math.radians(azimuth_deg)
        x_m = range_m * math.cos(rad)
        y_m = range_m * math.sin(rad)
        return tm.tracker.init_track(x_m, y_m)

    def add_mark(self, range_m: float, azimuth_deg: float, label: str = "MARK") -> MarkPoint:
        rad = math.radians(azimuth_deg)
        x_m = range_m * math.cos(rad)
        y_m = range_m * math.sin(rad)
        mp = MarkPoint(
            mark_id=self._next_mark_id,
            label=label,
            x_m=x_m,
            y_m=y_m,
            range_m=range_m,
            azimuth_deg=azimuth_deg,
            created_ts=datetime.now(timezone.utc).isoformat(),
        )
        self._next_mark_id += 1
        self.marks.append(mp)
        return mp

    def add_guard_zone(self, center_x_m: float, center_y_m: float, radius_m: float, label: str = "GUARD") -> GuardZone:
        gz = GuardZone(
            zone_id=self._next_zone_id,
            center_x_m=center_x_m,
            center_y_m=center_y_m,
            radius_m=radius_m,
            label=label,
        )
        self._next_zone_id += 1
        self.guard_zones.append(gz)
        return gz

    def clear_marks(self) -> None:
        self.marks.clear()

    def in_sector(self, azimuth_deg: float) -> bool:
        a = azimuth_deg % 360
        s = self.sector_start_deg % 360
        e = self.sector_end_deg % 360
        if s <= e:
            return s <= a <= e
        return a >= s or a <= e

    def apply_hold_to_tracker(self, tm: TrackManager) -> None:
        for tid in self.held_ids:
            tm.tracker.set_hold(tid, True)
        for tid, track in tm.tracker.tracks.items():
            if tid not in self.held_ids:
                tm.tracker.set_hold(tid, False)

    def effective_classification(self, track_id: int, auto_class: str) -> str:
        return self.tags.get(track_id, auto_class)

    def is_confirmed(self, hits: int) -> bool:
        return hits >= self.track_init_n
