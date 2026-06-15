#!/usr/bin/env python3
"""Radar C2 simulator entry point."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from radar_c2.analysis.monte_carlo import run_monte_carlo
from radar_c2.config import RadarConfig
from radar_c2.orchestrator.engine import SimulationEngine
from radar_c2.replay.player import TrackPlayer
from radar_c2.viz.dashboard import RadarDashboard


def cmd_simulate(args: argparse.Namespace) -> None:
    cfg = RadarConfig.from_profile(args.profile)
    cfg.simulation_dt_s = args.dt
    cfg.scenario_seed = args.seed
    if args.scenario:
        cfg.scenario_file = Path(args.scenario)
    engine = SimulationEngine(cfg)
    dashboard = RadarDashboard(max_range_m=cfg.max_range_m)

    if args.viz:
        engine.on_frame = lambda f: dashboard.update_frame(
            engine.truth_engine.latest(), f.tracks
        )

    engine.run(duration_s=args.duration, realtime=args.realtime)

    if args.viz:
        Path("data").mkdir(exist_ok=True)
        dashboard.save_frame("data/last_frame.png")
        print("Saved data/last_frame.png")


def cmd_replay(args: argparse.Namespace) -> None:
    player = TrackPlayer(Path(args.file))
    dashboard = RadarDashboard()
    dashboard.setup()
    for idx, (ts, packets, _) in enumerate(player.frames()):
        dashboard.update_frame({}, packets)
        if idx == 0 or idx == len(player) - 1:
            print(f"t={ts}us tracks={len(packets)}")
    Path("data").mkdir(exist_ok=True)
    dashboard.save_frame("data/replay_frame.png")
    print("Saved data/replay_frame.png")


def cmd_serve(args: argparse.Namespace) -> None:
    import uvicorn

    print(f"Radar C2 dashboard: http://{args.host}:{args.port}")
    uvicorn.run(
        "radar_c2.web.server:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
    )


def cmd_monte_carlo(args: argparse.Namespace) -> None:
    result = run_monte_carlo(args.runs, args.duration, args.seed)
    print(json.dumps({
        "runs": result.runs,
        "avg_range_rmse_m": round(result.avg_range_rmse_m, 2),
        "avg_detection_rate": round(result.avg_detection_rate, 3),
    }, indent=2))
    if args.output:
        Path(args.output).write_text(json.dumps({
            "runs": result.runs,
            "avg_range_rmse_m": result.avg_range_rmse_m,
            "avg_detection_rate": result.avg_detection_rate,
            "per_run": result.per_run,
        }, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="Radar Command & Control Simulator")
    sub = parser.add_subparsers(dest="command", required=True)

    sim = sub.add_parser("simulate", help="Run full simulation loop")
    sim.add_argument("--duration", type=float, default=10.0)
    sim.add_argument("--dt", type=float, default=0.05)
    sim.add_argument("--seed", type=int, default=42)
    sim.add_argument("--profile", default="dev")
    sim.add_argument("--scenario", type=str, default=None)
    sim.add_argument("--viz", action="store_true")
    sim.add_argument("--realtime", action="store_true")
    sim.set_defaults(func=cmd_simulate)

    rep = sub.add_parser("replay", help="Replay recorded session")
    rep.add_argument("file", type=str)
    rep.set_defaults(func=cmd_replay)

    srv = sub.add_parser("serve", help="Run local browser dashboard")
    srv.add_argument("--host", default="127.0.0.1")
    srv.add_argument("--port", type=int, default=8080)
    srv.add_argument("--reload", action="store_true")
    srv.set_defaults(func=cmd_serve)

    mc = sub.add_parser("monte-carlo", help="Batch statistical analysis")
    mc.add_argument("--runs", type=int, default=10)
    mc.add_argument("--duration", type=float, default=5.0)
    mc.add_argument("--seed", type=int, default=0)
    mc.add_argument("--output", type=str, default=None)
    mc.set_defaults(func=cmd_monte_carlo)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
