"""Simulation and runtime configuration."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None  # type: ignore


BACKEND_ROOT = Path(__file__).resolve().parents[1]


def resolve_backend_path(rel: str | Path) -> Path:
    p = Path(rel)
    return p if p.is_absolute() else BACKEND_ROOT / p


@dataclass
class RadarConfig:
    profile: str = "dev"
    sample_rate_hz: float = 10e6
    pri_samples: int = 4096
    max_range_m: float = 60_000.0
    max_targets: int = 16
    detection_threshold: float = 0.25
    simulation_dt_s: float = 0.05
    comm_mode: str = "sim"  # sim | uart | ethernet
    uart_port: str = "/dev/ttyUSB0"
    uart_baud: int = 115_200
    ethernet_host: str = "127.0.0.1"
    ethernet_port: int = 9000
    replay_dir: Path = field(default_factory=lambda: BACKEND_ROOT / "data/replay")
    scenario_seed: int = 42
    scenario_file: Optional[Path] = field(default_factory=lambda: BACKEND_ROOT / "scenarios/default.yaml")
    enable_adsb_fusion: bool = True
    enable_multi_radar: bool = False
    geofence_alert_m: float = 10_000.0
    radar_lat: float = 52.0
    radar_lon: float = 4.0
    log_dir: Path = field(default_factory=lambda: BACKEND_ROOT / "data/logs")

    @classmethod
    def from_profile(cls, name: str = "dev") -> "RadarConfig":
        path = BACKEND_ROOT / "config" / "profiles" / f"{name}.yaml"
        if not path.exists():
            return cls(profile=name, scenario_file=BACKEND_ROOT / "scenarios/default.yaml")
        data = _load_yaml(path)
        scenario = data.get("scenario_file")
        return cls(
            profile=name,
            sample_rate_hz=float(data.get("sample_rate_hz", 10e6)),
            max_range_m=float(data.get("max_range_m", 60_000)),
            detection_threshold=float(data.get("detection_threshold", 0.25)),
            simulation_dt_s=float(data.get("simulation_dt_s", 0.05)),
            scenario_seed=int(data.get("scenario_seed", 42)),
            scenario_file=resolve_backend_path(scenario) if scenario else BACKEND_ROOT / "scenarios/default.yaml",
            comm_mode=str(data.get("comm_mode", "sim")),
            uart_port=str(data.get("uart_port", "/dev/ttyUSB0")),
            uart_baud=int(data.get("uart_baud", 115_200)),
            enable_adsb_fusion=bool(data.get("enable_adsb_fusion", True)),
            enable_multi_radar=bool(data.get("enable_multi_radar", False)),
            geofence_alert_m=float(data.get("geofence_alert_m", 10_000)),
        )


def _load_yaml(path: Path) -> Dict[str, Any]:
    if yaml is None:
        raise RuntimeError("PyYAML required: pip install pyyaml")
    return yaml.safe_load(path.read_text()) or {}


DEFAULT_CONFIG = RadarConfig.from_profile("dev")
