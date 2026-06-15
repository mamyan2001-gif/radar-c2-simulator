"""Background simulation runner for the web dashboard."""

from __future__ import annotations

import asyncio
import io
import json
import math
import threading
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set

from radar_c2.analysis.intercept import compute_intercept
from radar_c2.config import BACKEND_ROOT, RadarConfig, resolve_backend_path
from radar_c2.export.streamer import ExportStreamer
from radar_c2.fusion.adsb_correlator import AdsbCorrelator
from radar_c2.ops.alert_workflow import AlertWorkflow
from radar_c2.ops.operator_state import OperatorState
from radar_c2.orchestrator.engine import SimulationEngine, SimulationFrame
from radar_c2.web.models import (
    AlertPayload,
    AuditEventPayload,
    EnvironmentPayload,
    FramePayload,
    FusionCorrelationPayload,
    GeofencePayload,
    GuardZonePayload,
    HilStatusPayload,
    MarkPayload,
    MeasurementTarget,
    MetricsPayload,
    MonteCarloResultPayload,
    SimStartRequest,
    SimStatus,
    SystemStatusPayload,
    ThreatPayload,
    TrackTarget,
    TruthTarget,
)


class SimulationRunner:
    SCAN_RPM = 12.0

    def __init__(self) -> None:
        self._engine: Optional[SimulationEngine] = None
        self._task: Optional[asyncio.Task] = None
        self._lock = threading.Lock()
        self._subscribers: Set[Callable[[FramePayload], None]] = set()
        self._frame_count = 0
        self._running = False
        self._profile = "dev"
        self._scenario_name = ""
        self._sweep_azimuth = 0.0
        self._audit_buffer: List[AuditEventPayload] = []
        self._mti_enabled = True
        self._packet_rate_hz = 0.0
        self._last_frame_ts = 0.0
        self.operator = OperatorState()
        self.alerts = AlertWorkflow()
        self.streamer = ExportStreamer()
        self._monte_carlo_result: Optional[MonteCarloResultPayload] = None
        self._last_saved: Optional[Path] = None

    @property
    def status(self) -> SimStatus:
        ts = self._engine.timestamp_us if self._engine else 0
        return SimStatus(
            running=self._running,
            timestamp_us=ts,
            frame_count=self._frame_count,
            profile=self._profile,
            scenario_name=self._scenario_name,
        )

    def subscribe(self, callback: Callable[[FramePayload], None]) -> None:
        self._subscribers.add(callback)

    def unsubscribe(self, callback: Callable[[FramePayload], None]) -> None:
        self._subscribers.discard(callback)

    def _broadcast(self, frame: FramePayload) -> None:
        for cb in list(self._subscribers):
            cb(frame)

    def _push_audit(self, kind: str, payload: dict) -> None:
        event = AuditEventPayload(
            ts=datetime.now(timezone.utc).isoformat(),
            kind=kind,
            payload=payload,
        )
        self._audit_buffer.append(event)
        if len(self._audit_buffer) > 200:
            self._audit_buffer = self._audit_buffer[-200:]

    def _sync_fpga(self) -> None:
        if not self._engine:
            return
        fpga = self._engine.fpga_sim
        op = self.operator
        fpga.mti_enabled = self._mti_enabled
        fpga.mti_blind_speed_mps = op.mti_blind_speed_mps
        fpga.stc_enabled = op.stc_enabled
        fpga.cfar_pfa = op.cfar_pfa
        fpga.sector_start_deg = op.sector_start_deg
        fpga.sector_end_deg = op.sector_end_deg

    def update_config(
        self,
        detection_threshold: Optional[float] = None,
        mti_enabled: Optional[bool] = None,
        sector_start_deg: Optional[float] = None,
        sector_end_deg: Optional[float] = None,
        stc_enabled: Optional[bool] = None,
        cfar_pfa: Optional[float] = None,
        track_init_m: Optional[int] = None,
        track_init_n: Optional[int] = None,
        mti_blind_speed_mps: Optional[float] = None,
        asterix_udp_enabled: Optional[bool] = None,
        asterix_udp_host: Optional[str] = None,
        asterix_udp_port: Optional[int] = None,
        json_feed_enabled: Optional[bool] = None,
        webhook_url: Optional[str] = None,
    ) -> None:
        if detection_threshold is not None and self._engine:
            self._engine.config.detection_threshold = max(0.01, min(0.95, detection_threshold))
        if mti_enabled is not None:
            self._mti_enabled = mti_enabled
        if sector_start_deg is not None:
            self.operator.sector_start_deg = sector_start_deg % 360
        if sector_end_deg is not None:
            self.operator.sector_end_deg = sector_end_deg % 360
        if stc_enabled is not None:
            self.operator.stc_enabled = stc_enabled
        if cfar_pfa is not None:
            self.operator.cfar_pfa = max(1e-6, min(0.01, cfar_pfa))
        if track_init_m is not None:
            self.operator.track_init_m = max(1, track_init_m)
        if track_init_n is not None:
            self.operator.track_init_n = max(1, track_init_n)
        if mti_blind_speed_mps is not None:
            self.operator.mti_blind_speed_mps = max(0.0, mti_blind_speed_mps)
        self.streamer.configure(
            asterix_udp_enabled=asterix_udp_enabled,
            asterix_udp_host=asterix_udp_host,
            asterix_udp_port=asterix_udp_port,
            json_feed_enabled=json_feed_enabled,
            webhook_url=webhook_url,
        )
        if any(v is not None for v in (asterix_udp_enabled, asterix_udp_host, asterix_udp_port, json_feed_enabled, webhook_url)):
            self.operator.asterix_udp_enabled = self.streamer.asterix_udp_enabled
            self.operator.asterix_udp_host = self.streamer.asterix_udp_host
            self.operator.asterix_udp_port = self.streamer.asterix_udp_port
            self.operator.json_feed_enabled = self.streamer.json_feed_enabled
            self.operator.webhook_url = self.streamer.webhook_url
        self._sync_fpga()
        self._push_audit("config_update", {"mti": self._mti_enabled})

    def track_action(self, action: str, track_id: Optional[int] = None, classification: Optional[str] = None, held: Optional[bool] = None, range_m: Optional[float] = None, azimuth_deg: Optional[float] = None) -> dict:
        if not self._engine:
            raise ValueError("Simulation not running")
        tm = self._engine.track_manager
        if action == "tag":
            if track_id is None or not classification:
                raise ValueError("track_id and classification required")
            self.operator.tag_track(track_id, classification)
            self._push_audit("track_tag", {"track_id": track_id, "class": classification})
            return {"ok": True, "track_id": track_id}
        if action == "drop":
            if track_id is None:
                raise ValueError("track_id required")
            self.operator.drop_track(track_id, tm)
            self._push_audit("track_drop", {"track_id": track_id})
            return {"ok": True}
        if action == "hold":
            if track_id is None or held is None:
                raise ValueError("track_id and held required")
            self.operator.hold_track(track_id, held)
            self.operator.apply_hold_to_tracker(tm)
            self._push_audit("track_hold", {"track_id": track_id, "held": held})
            return {"ok": True}
        if action == "hook":
            self.operator.hook_track(track_id)
            return {"ok": True, "hooked": track_id}
        if action == "init":
            if range_m is None or azimuth_deg is None:
                raise ValueError("range_m and azimuth_deg required")
            tid = self.operator.init_track(range_m, azimuth_deg, tm)
            self._push_audit("track_init", {"track_id": tid, "range_m": range_m})
            return {"ok": True, "track_id": tid}
        raise ValueError(f"Unknown action: {action}")

    def add_mark(self, range_m: float, azimuth_deg: float, label: str = "MARK") -> MarkPayload:
        mp = self.operator.add_mark(range_m, azimuth_deg, label)
        self._push_audit("mark_add", {"mark_id": mp.mark_id})
        return MarkPayload(**mp.__dict__)

    def add_guard_zone(self, center_x_m: float, center_y_m: float, radius_m: float, label: str = "GUARD") -> GuardZonePayload:
        gz = self.operator.add_guard_zone(center_x_m, center_y_m, radius_m, label)
        self._push_audit("guard_zone", {"zone_id": gz.zone_id})
        return GuardZonePayload(**gz.__dict__)

    def alert_action(self, track_id: int, message: str, action: str, operator_id: str = "OP1") -> bool:
        if action == "ack":
            ok = self.alerts.ack(track_id, message, operator_id)
        elif action == "investigate":
            ok = self.alerts.investigate(track_id, message, operator_id)
        elif action == "clear":
            ok = self.alerts.clear(track_id, message, operator_id)
        elif action == "ack_all":
            ok = True
            self.alerts.ack_all([], operator_id)
        else:
            raise ValueError("action must be ack|investigate|clear")
        if ok:
            self._push_audit("alert_" + action, {"track_id": track_id, "message": message})
        return ok

    def set_role(self, role: str, operator_id: str = "OP1") -> None:
        self.operator.operator_role = role
        self.operator.operator_id = operator_id

    def require_controller(self) -> None:
        if self.operator.operator_role == "viewer":
            raise PermissionError("Viewer role cannot perform this action")

    def _compute_display_range(self, truth: list, tracks: list, measurements: list, max_range_m: float) -> float:
        observed = [5000.0]
        for items in (truth, tracks, measurements):
            for t in items:
                observed.append(t.range_m)
                if hasattr(t, "x_m") and hasattr(t, "y_m"):
                    observed.append(math.hypot(t.x_m, t.y_m))
        fit = max(observed) * 1.2
        return min(max_range_m, max(8000.0, fit))

    def _heading_deg(self, vx: float, vy: float) -> float:
        if abs(vx) < 1e-6 and abs(vy) < 1e-6:
            return 0.0
        return math.degrees(math.atan2(vy, vx)) % 360

    def _classify_track(self, quality: int, coasting: bool, correlated: bool, sensor_ecm: bool) -> str:
        if sensor_ecm:
            return "hostile"
        if coasting or quality < 60:
            return "coasting"
        if correlated or quality >= 160:
            return "friendly"
        return "unknown"

    def _in_geofence(self, x_m: float, y_m: float, cx: float, cy: float, radius_m: float) -> bool:
        return math.hypot(x_m - cx, y_m - cy) <= radius_m

    def _build_fusion(self, engine: SimulationEngine, tracks: List[TrackTarget]) -> List[FusionCorrelationPayload]:
        if not engine.config.enable_adsb_fusion:
            return []
        adsb = AdsbCorrelator()
        reports = {r.icao: r for r in adsb.synthesize_reports(engine.scenario.aircraft)}
        out: List[FusionCorrelationPayload] = []
        for t in tracks:
            best_icao: Optional[int] = None
            best_dist = 1200.0
            for icao, rep in reports.items():
                dx = t.x_m - rep.range_m * math.cos(math.radians(rep.azimuth_deg))
                dy = t.y_m - rep.range_m * math.sin(math.radians(rep.azimuth_deg))
                d = math.hypot(dx, dy)
                if d < best_dist:
                    best_dist = d
                    best_icao = icao
            correlated = best_icao is not None and best_dist < 1200.0
            callsign = reports[best_icao].callsign if correlated and best_icao else ""
            out.append(
                FusionCorrelationPayload(
                    track_id=t.target_id,
                    adsb_icao=best_icao if correlated else None,
                    callsign=callsign,
                    correlated=correlated,
                    source="adsb+radar" if correlated else "radar",
                )
            )
        return out

    def _hil_status(self, engine: SimulationEngine) -> HilStatusPayload:
        bridge = engine.bridge
        tx = len(getattr(bridge, "tx_log", [])) if hasattr(bridge, "tx_log") else 0
        rx = len(getattr(bridge, "_rx", [])) if hasattr(bridge, "_rx") else 0
        return HilStatusPayload(
            comm_mode=engine.config.comm_mode,
            packets_tx=tx,
            packets_rx=rx,
            fpga_latency_us=engine.fpga_sim.process_us,
            last_jammed=engine.fpga_sim.last_jammed,
            uart_port=engine.config.uart_port,
            bridge_status="OK" if engine.running else "STBY",
        )

    def _guard_zone_alerts(self, tracks: List[TrackTarget]) -> List[AlertPayload]:
        out: List[AlertPayload] = []
        for gz in self.operator.guard_zones:
            for t in tracks:
                if self._in_geofence(t.x_m, t.y_m, gz.center_x_m, gz.center_y_m, gz.radius_m):
                    out.append(
                        AlertPayload(
                            track_id=t.target_id,
                            message=f"GUARD ZONE {gz.label}: TRK {t.target_id}",
                            severity="critical",
                            range_m=t.range_m,
                            azimuth_deg=t.azimuth_deg,
                            alert_key=self.alerts.key(t.target_id, f"GUARD ZONE {gz.label}: TRK {t.target_id}"),
                        )
                    )
        return out

    def _build_frame(self, engine: SimulationEngine, sim_frame: SimulationFrame) -> FramePayload:
        truth = engine.truth_engine.latest()
        ac_by_id = {a.aircraft_id: a for a in engine.scenario.aircraft}
        track_states = {t.track_id: t for t in engine.track_manager.tracker.active_tracks()}
        bundle = engine.scenario.bundle
        op = self.operator

        gf_payload: Optional[GeofencePayload] = None
        env_payload: Optional[EnvironmentPayload] = None
        th_payload: Optional[ThreatPayload] = None
        gf_center = (0.0, 0.0)
        gf_radius = 10000.0
        if bundle:
            gf = bundle.geofence
            gf_center = (gf.center_x_m, gf.center_y_m)
            gf_radius = gf.radius_m
            gf_payload = GeofencePayload(
                center_x_m=gf.center_x_m,
                center_y_m=gf.center_y_m,
                radius_m=gf.radius_m,
                label=gf.label,
            )
            env = bundle.environment
            env_payload = EnvironmentPayload(
                clutter_level=env.clutter_level,
                weather_attenuation_db=env.weather_attenuation_db,
                rain_enabled=env.rain_enabled,
                rain_center_x_m=env.rain_center[0],
                rain_center_y_m=env.rain_center[1],
                rain_radius_m=env.rain_radius_m,
                rain_attenuation_db=env.rain_attenuation_db,
            )
            th = bundle.threats
            th_payload = ThreatPayload(
                ecm_enabled=th.ecm_enabled,
                false_target_count=th.false_target_count,
                jamming_probability=th.jamming_probability,
                jamming_active=engine.fpga_sim.last_jammed,
            )

        truth_payload = [
            TruthTarget(
                aircraft_id=t.aircraft_id,
                range_m=t.range_m,
                azimuth_deg=t.azimuth_deg,
                radial_velocity_mps=t.radial_velocity_mps,
                strength=t.strength,
                altitude_m=ac_by_id[t.aircraft_id].altitude_m if t.aircraft_id in ac_by_id else 8000.0,
                x_m=ac_by_id[t.aircraft_id].x_m if t.aircraft_id in ac_by_id else t.range_m * math.cos(math.radians(t.azimuth_deg)),
                y_m=ac_by_id[t.aircraft_id].y_m if t.aircraft_id in ac_by_id else t.range_m * math.sin(math.radians(t.azimuth_deg)),
                vx_mps=ac_by_id[t.aircraft_id].vx_mps if t.aircraft_id in ac_by_id else 0.0,
                vy_mps=ac_by_id[t.aircraft_id].vy_mps if t.aircraft_id in ac_by_id else 0.0,
            )
            for t in truth.values()
        ]

        tracks_payload: List[TrackTarget] = []
        for p in sim_frame.tracks:
            st = track_states.get(p.target_id)
            if not st:
                continue
            if st.hits < op.track_init_n and not st.operator_init:
                continue
            x_m = st.x_m
            y_m = st.y_m
            vx = st.vx_mps
            vy = st.vy_mps
            coasting = p.quality < 60
            intercept = compute_intercept(p.target_id, x_m, y_m, vx, vy, gf_center, gf_radius)
            in_gf = self._in_geofence(x_m, y_m, gf_center[0], gf_center[1], gf_radius)
            tracks_payload.append(
                TrackTarget(
                    target_id=p.target_id,
                    range_m=p.range_m,
                    velocity_mps=p.velocity_mps,
                    azimuth_deg=p.azimuth_deg,
                    altitude_m=p.altitude_m,
                    strength=p.strength,
                    quality=p.quality,
                    x_m=x_m,
                    y_m=y_m,
                    vx_mps=vx,
                    vy_mps=vy,
                    heading_deg=self._heading_deg(vx, vy),
                    coasting=coasting,
                    in_geofence=in_gf,
                    held=st.held,
                    confirmed=st.hits >= op.track_init_n or st.operator_init,
                    cpa_range_m=intercept.cpa_range_m,
                    cpa_time_s=intercept.cpa_time_s,
                    geofence_eta_s=intercept.geofence_eta_s,
                )
            )

        fusion = self._build_fusion(engine, tracks_payload)
        fusion_by_id = {f.track_id: f for f in fusion}
        for t in tracks_payload:
            f = fusion_by_id.get(t.target_id)
            auto = self._classify_track(t.quality, t.coasting, bool(f and f.correlated), False)
            tagged = t.target_id in op.tags
            t.operator_tagged = tagged
            t.classification = op.effective_classification(t.target_id, auto)
            t.callsign = f.callsign if f and f.correlated else f"TK{t.target_id:03d}"

        meas_payload = [
            MeasurementTarget(
                range_m=m.range_m,
                azimuth_deg=m.azimuth_deg,
                velocity_mps=m.radial_velocity_mps,
                altitude_m=m.altitude_m,
                strength=m.strength,
                sensor_id=m.sensor_id,
            )
            for m in sim_frame.measurements
        ]

        display_range = self._compute_display_range(
            truth_payload, tracks_payload, meas_payload, engine.config.max_range_m
        )

        dt_s = engine.config.simulation_dt_s
        self._sweep_azimuth = (self._sweep_azimuth + 360.0 * self.SCAN_RPM / 60.0 * dt_s) % 360.0

        import time
        now = time.perf_counter()
        if self._last_frame_ts:
            self._packet_rate_hz = 1.0 / max(1e-6, now - self._last_frame_ts)
        self._last_frame_ts = now

        mode = "TRACK" if len(tracks_payload) >= 2 else "SEARCH"
        if not self._running:
            mode = "STBY"

        base_alerts = [
            AlertPayload(
                track_id=a.track_id,
                message=a.message,
                severity=a.severity,
                range_m=a.range_m,
                azimuth_deg=a.azimuth_deg,
                alert_key=self.alerts.key(a.track_id, a.message),
            )
            for a in sim_frame.alerts
        ]
        all_alerts = base_alerts + self._guard_zone_alerts(tracks_payload)
        self.alerts.sync_alerts(all_alerts, op.operator_id)
        alert_history = self.alerts.visible_alerts()
        alert_payload = [
            AlertPayload(
                track_id=a.track_id,
                message=a.message,
                severity=a.severity,
                range_m=a.range_m,
                azimuth_deg=a.azimuth_deg,
                state=a.state,
                alert_key=a.alert_key,
            )
            for a in alert_history
        ]

        for a in all_alerts:
            if a.severity == "critical" and self.streamer.webhook_url:
                self.streamer.webhook_alert(a.model_dump())

        marks = [MarkPayload(**m.__dict__) for m in op.marks]
        guard_zones = [GuardZonePayload(**g.__dict__) for g in op.guard_zones]

        frame = FramePayload(
            timestamp_us=engine.timestamp_us,
            max_range_m=engine.config.max_range_m,
            display_range_m=display_range,
            sweep_azimuth_deg=self._sweep_azimuth,
            truth=truth_payload,
            tracks=tracks_payload,
            measurements=meas_payload,
            alerts=alert_payload,
            metrics=MetricsPayload(
                range_rmse_m=sim_frame.metrics.range_rmse_m,
                velocity_rmse_mps=sim_frame.metrics.velocity_rmse_mps,
                detection_rate=sim_frame.metrics.detection_rate,
                track_count=sim_frame.metrics.track_count,
                truth_count=sim_frame.metrics.truth_count,
            ),
            geofence=gf_payload,
            environment=env_payload,
            threats=th_payload,
            system=SystemStatusPayload(
                mode=mode,
                comm_mode=engine.config.comm_mode,
                profile=engine.config.profile,
                scenario_name=self._scenario_name,
                recording=True,
                scan_rpm=self.SCAN_RPM,
                sector_start_deg=op.sector_start_deg,
                sector_end_deg=op.sector_end_deg,
                pri_us=410.0,
                sample_rate_mhz=engine.config.sample_rate_hz / 1e6,
                detection_threshold=engine.config.detection_threshold,
                enable_adsb_fusion=engine.config.enable_adsb_fusion,
                enable_multi_radar=engine.config.enable_multi_radar,
                mti_enabled=self._mti_enabled,
                stc_enabled=op.stc_enabled,
                cfar_pfa=op.cfar_pfa,
                track_init_m=op.track_init_m,
                track_init_n=op.track_init_n,
                mti_blind_speed_mps=op.mti_blind_speed_mps,
                asterix_udp_enabled=self.streamer.asterix_udp_enabled,
                json_feed_enabled=self.streamer.json_feed_enabled,
                hooked_track_id=op.hooked_track_id,
                operator_role=op.operator_role,
            ),
            fusion=fusion,
            audit_tail=list(self._audit_buffer[-20:]),
            marks=marks,
            guard_zones=guard_zones,
            hil=self._hil_status(engine),
            alert_history=alert_payload,
        )

        if engine.last_asterix:
            self.streamer.send_asterix(engine.last_asterix)
        self.streamer.publish_json({"timestamp_us": frame.timestamp_us, "tracks": [t.model_dump() for t in tracks_payload]})
        return frame

    async def start(self, req: SimStartRequest) -> None:
        await self.stop()
        self._profile = req.profile
        self._audit_buffer.clear()
        self._sweep_azimuth = 0.0
        self.alerts.reset()
        self.operator.reset()
        cfg = RadarConfig.from_profile(req.profile)
        cfg.simulation_dt_s = req.dt
        cfg.scenario_seed = req.seed
        cfg.max_range_m = req.max_range_m
        if req.scenario_file:
            name = Path(req.scenario_file).name
            scenario_path = BACKEND_ROOT / "scenarios" / name
            if not scenario_path.is_file():
                scenario_path = resolve_backend_path(req.scenario_file)
            if not scenario_path.is_file():
                raise ValueError(f"Scenario file not found: {req.scenario_file}")
            cfg.scenario_file = scenario_path
        try:
            self._engine = SimulationEngine(cfg)
            self._engine.start()
        except RuntimeError as exc:
            self._engine = None
            raise ValueError(str(exc)) from exc
        bundle = self._engine.scenario.bundle
        self._scenario_name = bundle.name if bundle else cfg.scenario_file.stem if cfg.scenario_file else "default"
        self._push_audit("sim_start", {"profile": req.profile, "scenario": self._scenario_name})
        self._frame_count = 0
        self._running = True
        self._sync_fpga()
        self._task = asyncio.create_task(self._loop(req.duration_s, req.dt))

    async def stop(self) -> Optional[Path]:
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

        saved: Optional[Path] = None
        with self._lock:
            if self._engine:
                if self._engine.running:
                    try:
                        saved = self._engine.recorder.save()
                        self._last_saved = saved
                    except OSError:
                        pass
                    self._engine.stop()
                self._engine = None
        self._push_audit("sim_stop", {})
        return saved

    async def _loop(self, duration_s: float, dt: float) -> None:
        assert self._engine is not None
        steps = int(duration_s / dt) if duration_s > 0 else None
        n = 0
        try:
            while self._running:
                if steps is not None and n >= steps:
                    break
                try:
                    frame = self._step()
                    self._broadcast(frame)
                    n += 1
                except Exception:
                    await asyncio.sleep(dt)
                    continue
                await asyncio.sleep(dt)
        finally:
            self._running = False
            with self._lock:
                if self._engine:
                    try:
                        self._last_saved = self._engine.recorder.save()
                    except OSError:
                        pass
                    self._engine.stop()

    def _step(self) -> FramePayload:
        assert self._engine is not None
        with self._lock:
            self._sync_fpga()
            self.operator.apply_hold_to_tracker(self._engine.track_manager)
            sim_frame = self._engine.step_once()
            self._frame_count += 1
            return self._build_frame(self._engine, sim_frame)

    async def replay_frames(self, path: Path, dt: float = 0.05, start_index: int = 0):
        from radar_c2.replay.player import TrackPlayer

        player = TrackPlayer(path)
        total = len(player)
        for idx, (ts, packets, raw) in enumerate(player.frames()):
            if idx < start_index:
                continue
            if not self._running:
                break
            yield FramePayload(
                timestamp_us=ts,
                max_range_m=50_000.0,
                truth=[],
                tracks=[
                    TrackTarget(
                        target_id=p.target_id,
                        range_m=p.range_m,
                        velocity_mps=p.velocity_mps,
                        azimuth_deg=p.azimuth_deg,
                        altitude_m=p.altitude_m,
                        strength=p.strength,
                        quality=p.quality,
                    )
                    for p in packets
                ],
                metrics=MetricsPayload(**raw.get("metrics", {})),
                alerts=[AlertPayload(**a) for a in raw.get("alerts", [])],
                replay_index=idx,
                replay_total=total,
            )
            await asyncio.sleep(dt)

    def export_session_zip(self) -> bytes:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("audit.json", json.dumps([e.model_dump() for e in self._audit_buffer], indent=2))
            zf.writestr("status.json", json.dumps(self.status.model_dump(), indent=2))
            zf.writestr("operator.json", json.dumps({
                "marks": [m.__dict__ for m in self.operator.marks],
                "guard_zones": [g.__dict__ for g in self.operator.guard_zones],
                "tags": self.operator.tags,
            }, indent=2))
            if self._last_saved and self._last_saved.exists():
                zf.writestr("replay.json", self._last_saved.read_text())
        return buf.getvalue()

    def set_monte_carlo_result(self, result: MonteCarloResultPayload) -> None:
        self._monte_carlo_result = result

    @property
    def monte_carlo_result(self) -> Optional[MonteCarloResultPayload]:
        return self._monte_carlo_result
