"""Software model of FPGA radar processing — outputs measurements, not tracks."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import List

from radar_c2.config import RadarConfig
from radar_c2.scenario.aircraft import Aircraft
from radar_c2.scenario.environment import EnvironmentModel
from radar_c2.scenario.threats import ThreatModel
from radar_c2.tracking.measurement import Measurement


@dataclass
class FpgaSimulator:
    config: RadarConfig
    environment: EnvironmentModel | None = None
    threats: ThreatModel | None = None
    _rng: random.Random | None = None
    last_jammed: bool = False
    mti_enabled: bool = True
    mti_blind_speed_mps: float = 2.0
    stc_enabled: bool = True
    cfar_pfa: float = 1e-4
    sector_start_deg: float = 0.0
    sector_end_deg: float = 360.0
    process_us: float = 85.0

    def __post_init__(self) -> None:
        self._rng = random.Random(self.config.scenario_seed)
        if self.environment is None:
            self.environment = EnvironmentModel(seed=self.config.scenario_seed)
        if self.threats is None:
            self.threats = ThreatModel(seed=self.config.scenario_seed + 1)

    def _in_sector(self, azimuth_deg: float) -> bool:
        a = azimuth_deg % 360
        s = self.sector_start_deg % 360
        e = self.sector_end_deg % 360
        if s <= e:
            return s <= a <= e
        return a >= s or a <= e

    def _effective_threshold(self, range_m: float) -> float:
        t = self.config.detection_threshold
        t += min(0.15, self.cfar_pfa * 500.0)
        if self.stc_enabled and self.config.max_range_m > 0:
            t *= max(0.35, (range_m / self.config.max_range_m) ** 0.45)
        return min(0.92, max(0.05, t))

    def process_frame(
        self, timestamp_us: int, truth: List[Aircraft]
    ) -> List[Measurement]:
        assert self._rng and self.environment and self.threats
        measurements: List[Measurement] = []

        jammed = self.threats.jamming_drop()
        self.last_jammed = jammed
        if jammed:
            measurements.extend(self.threats.inject_false_targets(timestamp_us))

        for ac in truth:
            if ac.range_m > self.config.max_range_m:
                continue
            if not self._in_sector(ac.azimuth_deg):
                continue
            rv = ac.radial_velocity_mps()
            if self.mti_enabled and abs(rv) < self.mti_blind_speed_mps:
                continue
            aspect = ac.aspect_factor()
            scale = self.environment.detection_probability_scale(ac.x_m, ac.y_m)
            thresh = self._effective_threshold(ac.range_m)
            p_detect = min(0.98, (1.0 - thresh) * scale * aspect)
            if self._rng.random() > p_detect:
                continue

            range_noise = self._rng.gauss(0, 25)
            az_noise = self._rng.gauss(0, 0.4)
            vel_noise = self._rng.gauss(0, 1.5)

            measurements.append(
                Measurement(
                    timestamp_us=timestamp_us,
                    range_m=max(0.0, ac.range_m + range_noise),
                    azimuth_deg=(ac.azimuth_deg + az_noise) % 360,
                    radial_velocity_mps=rv + vel_noise,
                    altitude_m=ac.altitude_m + self._rng.gauss(0, 20),
                    strength=ac.strength(aspect),
                    sensor_id=0,
                )
            )

        if self.environment.clutter_false_alarm():
            az = self._rng.uniform(self.sector_start_deg, self.sector_end_deg if self.sector_end_deg > self.sector_start_deg else 360)
            if self._in_sector(az):
                rv = self._rng.uniform(-50, 50)
                if not self.mti_enabled or abs(rv) >= self.mti_blind_speed_mps:
                    measurements.append(
                        Measurement(
                            timestamp_us=timestamp_us,
                            range_m=self._rng.uniform(2000, self.config.max_range_m),
                            azimuth_deg=az % 360,
                            radial_velocity_mps=rv,
                            altitude_m=self._rng.uniform(0, 5000),
                            strength=int(self._rng.uniform(500, 2000)),
                            sensor_id=0,
                        )
                    )

        if self.threats.ecm_enabled and self.threats.false_target_count > 0 and not jammed:
            measurements.extend(self.threats.inject_false_targets(timestamp_us))
        return measurements
