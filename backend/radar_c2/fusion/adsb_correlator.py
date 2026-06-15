"""Simulated ADS-B cooperative surveillance fusion."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

from radar_c2.scenario.aircraft import Aircraft
from radar_c2.tracking.measurement import Measurement


@dataclass
class AdsbReport:
    icao: int
    range_m: float
    azimuth_deg: float
    altitude_m: float
    callsign: str = ""


@dataclass
class AdsbCorrelator:
    gate_m: float = 1200.0

    def synthesize_reports(self, truth: List[Aircraft]) -> List[AdsbReport]:
        return [
            AdsbReport(
                icao=ac.aircraft_id,
                range_m=ac.range_m,
                azimuth_deg=ac.azimuth_deg,
                altitude_m=ac.altitude_m,
                callsign=f"AC{ac.aircraft_id:03d}",
            )
            for ac in truth
        ]

    def fuse(
        self,
        measurements: List[Measurement],
        adsb: List[AdsbReport],
        timestamp_us: int = 0,
    ) -> List[Measurement]:
        import math

        fused = list(measurements)
        for report in adsb:
            matched = False
            for meas in measurements:
                dx = meas.range_m * math.cos(math.radians(meas.azimuth_deg)) - report.range_m * math.cos(
                    math.radians(report.azimuth_deg)
                )
                dy = meas.range_m * math.sin(math.radians(meas.azimuth_deg)) - report.range_m * math.sin(
                    math.radians(report.azimuth_deg)
                )
                if math.hypot(dx, dy) < self.gate_m:
                    matched = True
                    break
            if not matched:
                fused.append(
                    Measurement(
                        timestamp_us=timestamp_us,
                        range_m=report.range_m,
                        azimuth_deg=report.azimuth_deg,
                        radial_velocity_mps=0.0,
                        altitude_m=report.altitude_m,
                        strength=5000,
                        sensor_id=1,
                    )
                )
        return fused
