"""Geofence alerting engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

import math


@dataclass
class Geofence:
    center_x_m: float = 0.0
    center_y_m: float = 0.0
    radius_m: float = 10_000.0
    label: str = "GEOFENCE"


@dataclass
class Alert:
    track_id: int
    message: str
    severity: str  # info | warn | critical
    range_m: float
    azimuth_deg: float


@dataclass
class AlertEngine:
    geofence: Geofence = field(default_factory=Geofence)
    _active: Dict[int, Alert] = field(default_factory=dict)

    def check_track(
        self,
        track_id: int,
        range_m: float,
        azimuth_deg: float,
    ) -> Optional[Alert]:
        rad = math.radians(azimuth_deg)
        x = range_m * math.cos(rad)
        y = range_m * math.sin(rad)
        dx = x - self.geofence.center_x_m
        dy = y - self.geofence.center_y_m
        dist = math.hypot(dx, dy)

        if dist <= self.geofence.radius_m:
            alert = Alert(
                track_id=track_id,
                message=f"Track {track_id} entered {self.geofence.label}",
                severity="critical" if dist < self.geofence.radius_m * 0.5 else "warn",
                range_m=range_m,
                azimuth_deg=azimuth_deg,
            )
            self._active[track_id] = alert
            return alert

        self._active.pop(track_id, None)
        return None

    @property
    def active_alerts(self) -> List[Alert]:
        return list(self._active.values())
