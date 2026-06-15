"""Aircraft state model for scenario simulation."""

from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import List, Optional, Tuple


@dataclass
class Aircraft:
    aircraft_id: int
    x_m: float
    y_m: float
    vx_mps: float
    vy_mps: float
    rcs_dbsm: float = 10.0
    altitude_m: float = 8000.0
    waypoints: List[Tuple[float, float]] = field(default_factory=list)
    _wp_idx: int = 0

    def step(self, dt_s: float) -> None:
        if self.waypoints:
            self._follow_waypoint(dt_s)
        else:
            self.x_m += self.vx_mps * dt_s
            self.y_m += self.vy_mps * dt_s

    def _follow_waypoint(self, dt_s: float) -> None:
        if self._wp_idx >= len(self.waypoints):
            self.x_m += self.vx_mps * dt_s
            self.y_m += self.vy_mps * dt_s
            return
        tx, ty = self.waypoints[self._wp_idx]
        dx, dy = tx - self.x_m, ty - self.y_m
        dist = math.hypot(dx, dy)
        speed = math.hypot(self.vx_mps, self.vy_mps)
        if dist < max(50.0, speed * dt_s):
            self._wp_idx += 1
            return
        self.vx_mps = speed * dx / dist
        self.vy_mps = speed * dy / dist
        self.x_m += self.vx_mps * dt_s
        self.y_m += self.vy_mps * dt_s

    @property
    def range_m(self) -> float:
        return math.hypot(self.x_m, self.y_m)

    @property
    def azimuth_deg(self) -> float:
        return math.degrees(math.atan2(self.y_m, self.x_m)) % 360

    def radial_velocity_mps(self) -> float:
        r = self.range_m
        if r < 1e-6:
            return 0.0
        return (self.vx_mps * self.x_m + self.vy_mps * self.y_m) / r

    def strength(self, aspect_factor: float = 1.0) -> int:
        return min(65535, max(0, int((self.rcs_dbsm + 20) * 800 * aspect_factor)))

    def aspect_factor(self) -> float:
        heading = math.degrees(math.atan2(self.vy_mps, self.vx_mps))
        aspect = abs((heading - self.azimuth_deg + 180) % 360 - 180)
        return 0.4 + 0.6 * math.cos(math.radians(aspect))
