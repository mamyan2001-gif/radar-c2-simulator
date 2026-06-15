"""ECM / false target injection."""

from __future__ import annotations

from dataclasses import dataclass, field
import random
from typing import List

from radar_c2.tracking.measurement import Measurement


@dataclass
class ThreatModel:
    ecm_enabled: bool = False
    false_target_count: int = 0
    jamming_probability: float = 0.0
    seed: int = 99
    _rng: random.Random = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._rng = random.Random(self.seed)

    def inject_false_targets(self, timestamp_us: int) -> List[Measurement]:
        if not self.ecm_enabled or self.false_target_count <= 0:
            return []
        out: List[Measurement] = []
        for i in range(self.false_target_count):
            out.append(
                Measurement(
                    timestamp_us=timestamp_us,
                    range_m=self._rng.uniform(5000, 40000),
                    azimuth_deg=self._rng.uniform(0, 360),
                    radial_velocity_mps=self._rng.uniform(-200, 200),
                    altitude_m=self._rng.uniform(3000, 12000),
                    strength=int(self._rng.uniform(1000, 4000)),
                    sensor_id=99,
                )
            )
        return out

    def jamming_drop(self) -> bool:
        return self.ecm_enabled and self._rng.random() < self.jamming_probability
