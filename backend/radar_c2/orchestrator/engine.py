"""Simulation orchestration engine — full professional pipeline."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, List, Optional

from radar_c2.analysis.metrics import MetricsEngine
from radar_c2.bridge.base import CommBridge
from radar_c2.bridge.ethernet_sim import SimulatedEthernetBridge
from radar_c2.bridge.fpga_sim import FpgaSimulator
from radar_c2.bridge.uart_hw import HardwareUartBridge
from radar_c2.bridge.uart_sim import SimulatedUartBridge
from radar_c2.config import RadarConfig, DEFAULT_CONFIG, resolve_backend_path
from radar_c2.fusion.adsb_correlator import AdsbCorrelator
from radar_c2.fusion.multi_radar import MultiRadarFusion
from radar_c2.ops.alerts import AlertEngine, Geofence
from radar_c2.ops.audit import AuditLogger
from radar_c2.protocol.asterix import encode_cat048_tracks
from radar_c2.protocol.packet_v2 import RadarPacketV2
from radar_c2.replay.recorder import TrackRecorder
from radar_c2.scenario.generator import ScenarioGenerator
from radar_c2.tracking.ground_truth import GroundTruthEngine
from radar_c2.tracking.measurement import Measurement
from radar_c2.tracking.track_manager import TrackManager


@dataclass
class SimulationFrame:
    timestamp_us: int
    measurements: List[Measurement]
    tracks: List[RadarPacketV2]
    alerts: list
    metrics: object
    max_range_m: float


@dataclass
class SimulationEngine:
    config: RadarConfig = field(default_factory=lambda: DEFAULT_CONFIG)
    scenario: ScenarioGenerator = field(init=False)
    truth_engine: GroundTruthEngine = field(default_factory=GroundTruthEngine)
    fpga_sim: FpgaSimulator = field(init=False)
    track_manager: TrackManager = field(default_factory=TrackManager)
    bridge: CommBridge = field(init=False)
    recorder: TrackRecorder = field(init=False)
    metrics: MetricsEngine = field(default_factory=MetricsEngine)
    alerts: AlertEngine = field(init=False)
    audit: AuditLogger = field(init=False)
    adsb: AdsbCorrelator = field(default_factory=AdsbCorrelator)
    multi_radar: MultiRadarFusion = field(default_factory=MultiRadarFusion)
    timestamp_us: int = 0
    running: bool = False
    on_frame: Optional[Callable[[SimulationFrame], None]] = None
    last_asterix: bytes = b""

    def __post_init__(self) -> None:
        sf = self.config.scenario_file
        self.scenario = ScenarioGenerator(
            seed=self.config.scenario_seed,
            scenario_file=Path(sf) if sf else None,
        )
        env = self.scenario.bundle.environment if self.scenario.bundle else None
        threats = self.scenario.bundle.threats if self.scenario.bundle else None
        self.fpga_sim = FpgaSimulator(self.config, environment=env, threats=threats)
        self.bridge = self._create_bridge()
        self.recorder = TrackRecorder(self.config.replay_dir)
        self.audit = AuditLogger(self.config.log_dir)
        gf = self.scenario.bundle.geofence if self.scenario.bundle else None
        self.alerts = AlertEngine(
            geofence=gf or Geofence(radius_m=self.config.geofence_alert_m)
        )

    def _create_bridge(self) -> CommBridge:
        if self.config.comm_mode == "uart":
            return HardwareUartBridge(self.config.uart_port, self.config.uart_baud)
        if self.config.comm_mode == "ethernet":
            return SimulatedEthernetBridge(self.config.ethernet_host, self.config.ethernet_port)
        return SimulatedUartBridge()

    def start(self) -> None:
        self.scenario.reload()
        self.track_manager.reset()
        self.metrics = MetricsEngine()
        self.truth_engine = GroundTruthEngine()
        self.alerts._active.clear()
        self.timestamp_us = 0
        self.bridge.open()
        self.running = True
        self.audit.event("sim_start", {"profile": self.config.profile})

    def stop(self) -> None:
        self.running = False
        self.bridge.close()
        self.audit.event("sim_stop", {"frames": self.recorder.frame_count})

    def step_once(self) -> SimulationFrame:
        dt = self.config.simulation_dt_s
        self.scenario.step(dt)
        self.timestamp_us += int(dt * 1_000_000)

        truth = self.truth_engine.snapshot(self.scenario.aircraft)
        measurements = self.fpga_sim.process_frame(self.timestamp_us, self.scenario.aircraft)

        if self.config.enable_adsb_fusion:
            adsb = self.adsb.synthesize_reports(self.scenario.aircraft)
            measurements = self.adsb.fuse(measurements, adsb, self.timestamp_us)

        if self.config.enable_multi_radar:
            secondary = self.multi_radar.generate_secondary(self.timestamp_us, measurements)
            measurements = self.multi_radar.fuse(measurements, secondary)

        tracks_state = self.track_manager.process(self.timestamp_us, measurements, dt)
        tracks = self.track_manager.to_packets(self.timestamp_us, tracks_state)

        active_alerts = []
        for t in tracks:
            alert = self.alerts.check_track(t.target_id, t.range_m, t.azimuth_deg)
            if alert:
                active_alerts.append(alert)
                self.audit.event("alert", {"track_id": t.target_id, "msg": alert.message})

        for pkt in tracks:
            self.bridge.send(pkt)

        list(self.bridge.poll())
        frame_metrics = self.metrics.compute(truth, tracks)
        self.recorder.record(self.timestamp_us, tracks, measurements, frame_metrics, active_alerts)
        self.last_asterix = encode_cat048_tracks(tracks)

        frame = SimulationFrame(
            timestamp_us=self.timestamp_us,
            measurements=measurements,
            tracks=tracks,
            alerts=active_alerts,
            metrics=frame_metrics,
            max_range_m=self.config.max_range_m,
        )
        if self.on_frame:
            self.on_frame(frame)
        return frame

    def run(self, duration_s: float = 10.0, realtime: bool = False) -> Path:
        self.start()
        steps = int(duration_s / self.config.simulation_dt_s)
        t0 = time.perf_counter()
        for _ in range(steps):
            self.step_once()
            if realtime:
                time.sleep(self.config.simulation_dt_s)
        elapsed = time.perf_counter() - t0
        self.stop()
        path = self.recorder.save()
        print(f"Simulation complete: {self.recorder.frame_count} frames in {elapsed:.2f}s")
        print(f"Replay saved to {path}")
        print(f"Avg range RMSE: {self.metrics.avg_range_rmse:.1f} m")
        return path
