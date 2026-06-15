"""Scenario generator with YAML + random fallback."""

from __future__ import annotations

import copy
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

from radar_c2.config import resolve_backend_path
from radar_c2.scenario.aircraft import Aircraft
from radar_c2.scenario.loader import ScenarioBundle, load_scenario


@dataclass
class ScenarioGenerator:
    seed: int = 42
    max_aircraft: int = 6
    spawn_radius_m: tuple[float, float] = (5_000.0, 40_000.0)
    speed_mps: tuple[float, float] = (80.0, 350.0)
    scenario_file: Optional[Path] = None
    aircraft: List[Aircraft] = field(default_factory=list)
    bundle: Optional[ScenarioBundle] = None
    _rng: random.Random = field(init=False, repr=False)
    _initial_aircraft: List[Aircraft] = field(default_factory=list, init=False, repr=False)

    def __post_init__(self) -> None:
        self._rng = random.Random(self.seed)
        if self.scenario_file:
            path = resolve_backend_path(self.scenario_file)
            if path.exists():
                self.load_file(path)
            elif not self.aircraft:
                self.reset()
        elif not self.aircraft:
            self.reset()
        self._snapshot()

    def _snapshot(self) -> None:
        self._initial_aircraft = [copy.deepcopy(ac) for ac in self.aircraft]

    def load_file(self, path: Path) -> None:
        self.bundle = load_scenario(path)
        self.aircraft = list(self.bundle.aircraft)
        self.seed = self.bundle.seed
        self._rng = random.Random(self.seed)
        self._snapshot()

    def reload(self) -> None:
        """Reset aircraft to initial scenario positions."""
        if self._initial_aircraft:
            self.aircraft = [copy.deepcopy(ac) for ac in self._initial_aircraft]
            self._rng = random.Random(self.seed)
            return
        if self.scenario_file:
            path = resolve_backend_path(self.scenario_file)
            if path.exists():
                self.load_file(path)
                return
        self.reset()
        self._snapshot()

    def reset(self) -> None:
        self._rng = random.Random(self.seed)
        self.aircraft = []
        for idx in range(self._rng.randint(2, self.max_aircraft)):
            self.aircraft.append(self._spawn_one(idx + 1))
        self._snapshot()

    def _spawn_one(self, aircraft_id: int) -> Aircraft:
        import math

        angle = self._rng.uniform(0, 6.28318)
        radius = self._rng.uniform(*self.spawn_radius_m)
        speed = self._rng.uniform(*self.speed_mps)
        heading = angle + self._rng.uniform(-0.8, 0.8)
        return Aircraft(
            aircraft_id=aircraft_id,
            x_m=radius * math.cos(angle),
            y_m=radius * math.sin(angle),
            vx_mps=speed * math.cos(heading),
            vy_mps=speed * math.sin(heading),
            rcs_dbsm=self._rng.uniform(-5, 25),
            altitude_m=self._rng.uniform(5000, 12000),
        )

    def step(self, dt_s: float) -> None:
        for ac in self.aircraft:
            ac.step(dt_s)
