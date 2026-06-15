"""Nearest-neighbor gating association."""

from __future__ import annotations

import math
from typing import Dict, List, Tuple

from radar_c2.tracking.measurement import Measurement


def associate_measurements(
    tracks: Dict[int, "TrackState"],
    measurements: List[Measurement],
    gate_m: float = 800.0,
) -> Tuple[Dict[int, Measurement], List[Measurement]]:
    from radar_c2.tracking.kalman_tracker import TrackState

    assigned: Dict[int, Measurement] = {}
    unassigned: List[Measurement] = list(measurements)

    for tid, track in tracks.items():
        best: Measurement | None = None
        best_dist = gate_m
        for meas in unassigned:
            dx = track.x_m - meas.range_m * math.cos(math.radians(meas.azimuth_deg))
            dy = track.y_m - meas.range_m * math.sin(math.radians(meas.azimuth_deg))
            dist = math.hypot(dx, dy)
            if dist < best_dist:
                best_dist = dist
                best = meas
        if best is not None:
            assigned[tid] = best
            unassigned.remove(best)

    return assigned, unassigned
