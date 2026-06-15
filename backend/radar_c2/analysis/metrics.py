"""Truth vs track performance metrics."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List

import math

from radar_c2.protocol.packet_v2 import RadarPacketV2
from radar_c2.tracking.ground_truth import GroundTruthTrack


@dataclass
class FrameMetrics:
    range_rmse_m: float = 0.0
    velocity_rmse_mps: float = 0.0
    track_count: int = 0
    truth_count: int = 0
    detection_rate: float = 0.0


@dataclass
class MetricsEngine:
    history: List[FrameMetrics] = field(default_factory=list)

    def compute(
        self,
        truth: Dict[int, GroundTruthTrack],
        tracks: List[RadarPacketV2],
    ) -> FrameMetrics:
        if not truth:
            m = FrameMetrics(track_count=len(tracks))
            self.history.append(m)
            return m

        errors_r: List[float] = []
        errors_v: List[float] = []
        matched_truth = 0

        for trk in tracks:
            best = None
            best_dist = 1e9
            for t in truth.values():
                dx = trk.range_m * math.cos(math.radians(trk.azimuth_deg)) - t.range_m * math.cos(
                    math.radians(t.azimuth_deg)
                )
                dy = trk.range_m * math.sin(math.radians(trk.azimuth_deg)) - t.range_m * math.sin(
                    math.radians(t.azimuth_deg)
                )
                d = math.hypot(dx, dy)
                if d < best_dist:
                    best_dist = d
                    best = t
            if best and best_dist < 1500:
                errors_r.append(abs(trk.range_m - best.range_m))
                errors_v.append(abs(trk.velocity_mps - best.radial_velocity_mps))
                matched_truth += 1

        def rmse(vals: List[float]) -> float:
            if not vals:
                return 0.0
            return math.sqrt(sum(v * v for v in vals) / len(vals))

        m = FrameMetrics(
            range_rmse_m=rmse(errors_r),
            velocity_rmse_mps=rmse(errors_v),
            track_count=len(tracks),
            truth_count=len(truth),
            detection_rate=matched_truth / max(1, len(truth)),
        )
        self.history.append(m)
        return m

    @property
    def avg_range_rmse(self) -> float:
        if not self.history:
            return 0.0
        return sum(h.range_rmse_m for h in self.history) / len(self.history)
