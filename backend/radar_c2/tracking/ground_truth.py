"""Ground-truth tracking engine for scenario comparison."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List

from radar_c2.scenario.aircraft import Aircraft


@dataclass
class GroundTruthTrack:
    aircraft_id: int
    range_m: float
    azimuth_deg: float
    radial_velocity_mps: float
    strength: int


@dataclass
class GroundTruthEngine:
    history: List[Dict[int, GroundTruthTrack]] = field(default_factory=list)

    def snapshot(self, aircraft: List[Aircraft]) -> Dict[int, GroundTruthTrack]:
        tracks = {
            ac.aircraft_id: GroundTruthTrack(
                aircraft_id=ac.aircraft_id,
                range_m=ac.range_m,
                azimuth_deg=ac.azimuth_deg,
                radial_velocity_mps=ac.radial_velocity_mps(),
                strength=ac.strength(),
            )
            for ac in aircraft
        }
        self.history.append(tracks)
        return tracks

    def latest(self) -> Dict[int, GroundTruthTrack]:
        return self.history[-1] if self.history else {}
