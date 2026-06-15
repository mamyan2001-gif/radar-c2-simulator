"""Multi-radar fusion (simulated second sensor)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List

from radar_c2.tracking.measurement import Measurement


@dataclass
class RadarSite:
    site_id: int
    offset_x_m: float = 0.0
    offset_y_m: float = 0.0
    bearing_offset_deg: float = 0.0


@dataclass
class MultiRadarFusion:
    sites: List[RadarSite] | None = None

    def __post_init__(self) -> None:
        if self.sites is None:
            self.sites = [
                RadarSite(site_id=0),
                RadarSite(site_id=1, offset_x_m=5000.0, bearing_offset_deg=15.0),
            ]

    def generate_secondary(
        self, timestamp_us: int, primary: List[Measurement]
    ) -> List[Measurement]:
        import math
        import random

        rng = random.Random(timestamp_us)
        secondary: List[Measurement] = []
        site = self.sites[1] if len(self.sites) > 1 else self.sites[0]
        for m in primary:
            if rng.random() > 0.7:
                continue
            secondary.append(
                Measurement(
                    timestamp_us=timestamp_us,
                    range_m=m.range_m + rng.gauss(0, 40) + site.offset_x_m * 0.01,
                    azimuth_deg=(m.azimuth_deg + site.bearing_offset_deg + rng.gauss(0, 0.5)) % 360,
                    radial_velocity_mps=m.radial_velocity_mps + rng.gauss(0, 1),
                    altitude_m=m.altitude_m,
                    strength=max(0, m.strength - 500),
                    sensor_id=site.site_id,
                )
            )
        return secondary

    def fuse(self, primary: List[Measurement], secondary: List[Measurement]) -> List[Measurement]:
        return primary + secondary
