"""Scenario YAML read/write for editor API."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

import yaml

from radar_c2.scenario.loader import load_scenario


def scenario_to_dict(path: Path) -> Dict[str, Any]:
    bundle = load_scenario(path)
    data: Dict[str, Any] = yaml.safe_load(path.read_text()) or {}
    data.setdefault("name", bundle.name)
    data.setdefault("seed", bundle.seed)
    return data


def save_scenario(path: Path, data: Dict[str, Any]) -> None:
    load_scenario_from_dict(data)  # validate
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, default_flow_style=False, sort_keys=False))


def load_scenario_from_dict(data: Dict[str, Any]) -> None:
    """Validate structure by parsing through loader logic."""
    import tempfile

    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False) as f:
        yaml.safe_dump(data, f, default_flow_style=False)
        tmp = Path(f.name)
    try:
        load_scenario(tmp)
    finally:
        tmp.unlink(missing_ok=True)
