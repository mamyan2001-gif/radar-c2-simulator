"""YAML scenario loader."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from radar_c2.ops.alerts import Geofence
from radar_c2.scenario.aircraft import Aircraft
from radar_c2.scenario.environment import EnvironmentModel
from radar_c2.scenario.threats import ThreatModel


@dataclass
class ScenarioBundle:
    name: str
    aircraft: List[Aircraft]
    geofence: Geofence
    environment: EnvironmentModel
    threats: ThreatModel
    seed: int = 42


def load_scenario(path: Path) -> ScenarioBundle:
    data: Dict[str, Any] = yaml.safe_load(path.read_text()) or {}
    aircraft: List[Aircraft] = []

    for ac in data.get("aircraft", []):
        aircraft.append(
            Aircraft(
                aircraft_id=int(ac["id"]),
                x_m=float(ac["x_m"]),
                y_m=float(ac["y_m"]),
                vx_mps=float(ac["vx_mps"]),
                vy_mps=float(ac["vy_mps"]),
                rcs_dbsm=float(ac.get("rcs_dbsm", 10)),
                altitude_m=float(ac.get("altitude_m", 8000)),
            )
        )

    for wp in data.get("waypoints", []):
        pts = [tuple(p) for p in wp["points"]]
        x0, y0 = pts[0]
        aircraft.append(
            Aircraft(
                aircraft_id=int(wp["id"]),
                x_m=x0,
                y_m=y0,
                vx_mps=0.0,
                vy_mps=0.0,
                rcs_dbsm=float(wp.get("rcs_dbsm", 10)),
                altitude_m=float(wp.get("altitude_m", 8000)),
                waypoints=pts,
            )
        )
        if wp.get("speed_mps"):
            spd = float(wp["speed_mps"])
            if len(pts) > 1:
                dx, dy = pts[1][0] - x0, pts[1][1] - y0
                d = (dx * dx + dy * dy) ** 0.5
                if d > 0:
                    aircraft[-1].vx_mps = spd * dx / d
                    aircraft[-1].vy_mps = spd * dy / d

    gf = data.get("geofence", {})
    env = data.get("environment", {})
    rain = env.get("rain_zone", {})
    th = data.get("threats", {}).get("ecm", {})

    return ScenarioBundle(
        name=str(data.get("name", path.stem)),
        seed=int(data.get("seed", 42)),
        aircraft=aircraft,
        geofence=Geofence(
            center_x_m=float(gf.get("center_x_m", 0)),
            center_y_m=float(gf.get("center_y_m", 0)),
            radius_m=float(gf.get("radius_m", 10000)),
            label=str(gf.get("label", "GEOFENCE")),
        ),
        environment=EnvironmentModel(
            clutter_level=float(env.get("clutter_level", 0.15)),
            weather_attenuation_db=float(env.get("weather_attenuation_db", 0)),
            rain_enabled=bool(rain.get("enabled", False)),
            rain_center=(float(rain.get("center_x_m", 0)), float(rain.get("center_y_m", 0))),
            rain_radius_m=float(rain.get("radius_m", 5000)),
            rain_attenuation_db=float(rain.get("attenuation_db", 6)),
            seed=int(data.get("seed", 42)) + 3,
        ),
        threats=ThreatModel(
            ecm_enabled=bool(th.get("enabled", False)),
            false_target_count=int(th.get("false_target_count", 0)),
            jamming_probability=float(th.get("jamming_probability", 0)),
            seed=int(data.get("seed", 42)) + 7,
        ),
    )
