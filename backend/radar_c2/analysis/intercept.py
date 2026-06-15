"""CPA and geofence ETA for tracks."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional


@dataclass
class InterceptInfo:
    track_id: int
    cpa_range_m: float
    cpa_time_s: float
    geofence_eta_s: Optional[float]
    closing: bool


def _dist_to_circle(x: float, y: float, vx: float, vy: float, cx: float, cy: float, radius: float) -> Optional[float]:
    """Time until track enters circle; None if not closing toward it."""
    dx, dy = x - cx, y - cy
    dist = math.hypot(dx, dy)
    if dist <= radius:
        return 0.0
    speed = math.hypot(vx, vy)
    if speed < 0.5:
        return None
    # Closing speed toward center
    closing = -(dx * vx + dy * vy) / max(dist, 1e-6)
    if closing <= 0:
        return None
    margin = dist - radius
    return margin / closing


def compute_intercept(
    track_id: int,
    x_m: float,
    y_m: float,
    vx_mps: float,
    vy_mps: float,
    geofence_center: tuple[float, float],
    geofence_radius_m: float,
) -> InterceptInfo:
    speed = math.hypot(vx_mps, vy_mps)
    cpa_range = math.hypot(x_m, y_m)
    cpa_time = cpa_range / speed if speed > 0.5 else 9999.0

    gx, gy = geofence_center
    eta = _dist_to_circle(x_m, y_m, vx_mps, vy_mps, gx, gy, geofence_radius_m)

    closing = False
    if speed > 0.5:
        r = math.hypot(x_m, y_m)
        if r > 1:
            closing = (x_m * vx_mps + y_m * vy_mps) / r < 0

    return InterceptInfo(
        track_id=track_id,
        cpa_range_m=cpa_range,
        cpa_time_s=min(cpa_time, 9999.0),
        geofence_eta_s=eta,
        closing=closing,
    )
