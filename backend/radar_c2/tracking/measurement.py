"""Radar measurement (pre-track association)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Measurement:
    timestamp_us: int
    range_m: float
    azimuth_deg: float
    radial_velocity_mps: float
    altitude_m: float
    strength: int
    sensor_id: int = 0
