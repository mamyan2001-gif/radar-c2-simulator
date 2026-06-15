"""Clutter, weather, and rain zone attenuation."""

from __future__ import annotations

from dataclasses import dataclass
import math
import random
from typing import Optional


@dataclass
class EnvironmentModel:
    clutter_level: float = 0.15
    weather_attenuation_db: float = 0.0
    rain_enabled: bool = False
    rain_center: tuple[float, float] = (0.0, 0.0)
    rain_radius_m: float = 5000.0
    rain_attenuation_db: float = 6.0
    seed: int = 0
    _rng: random.Random | None = None

    def __post_init__(self) -> None:
        self._rng = random.Random(self.seed)

    def detection_probability_scale(self, x_m: float, y_m: float) -> float:
        scale = 1.0 - self.clutter_level
        scale *= 10 ** (-self.weather_attenuation_db / 20.0)
        if self.rain_enabled:
            dx = x_m - self.rain_center[0]
            dy = y_m - self.rain_center[1]
            if math.hypot(dx, dy) <= self.rain_radius_m:
                scale *= 10 ** (-self.rain_attenuation_db / 20.0)
        return max(0.05, min(1.0, scale))

    def clutter_false_alarm(self) -> bool:
        assert self._rng is not None
        return self._rng.random() < self.clutter_level * 0.05
