"""Monte Carlo batch analysis."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

from radar_c2.analysis.metrics import MetricsEngine
from radar_c2.config import RadarConfig
from radar_c2.orchestrator.engine import SimulationEngine


@dataclass
class MonteCarloResult:
    runs: int
    avg_range_rmse_m: float
    avg_detection_rate: float
    per_run: List[Dict[str, float]]


def run_monte_carlo(runs: int = 10, duration_s: float = 5.0, seed_base: int = 0) -> MonteCarloResult:
    per_run: List[Dict[str, float]] = []
    for i in range(runs):
        cfg = RadarConfig(scenario_seed=seed_base + i)
        engine = SimulationEngine(cfg)
        engine.start()
        steps = int(duration_s / cfg.simulation_dt_s)
        for _ in range(steps):
            engine.step_once()
        engine.stop()
        per_run.append(
            {
                "range_rmse_m": engine.metrics.avg_range_rmse,
                "detection_rate": (
                    sum(m.detection_rate for m in engine.metrics.history) / max(1, len(engine.metrics.history))
                ),
            }
        )
    return MonteCarloResult(
        runs=runs,
        avg_range_rmse_m=sum(r["range_rmse_m"] for r in per_run) / runs,
        avg_detection_rate=sum(r["detection_rate"] for r in per_run) / runs,
        per_run=per_run,
    )
