"""Comprehensive tests for professional features."""

import struct
from pathlib import Path

import pytest

from radar_c2.analysis.metrics import MetricsEngine
from radar_c2.analysis.monte_carlo import run_monte_carlo
from radar_c2.config import RadarConfig
from radar_c2.fusion.adsb_correlator import AdsbCorrelator
from radar_c2.fusion.multi_radar import MultiRadarFusion
from radar_c2.ops.alerts import AlertEngine, Geofence
from radar_c2.orchestrator.engine import SimulationEngine
from radar_c2.protocol.asterix import decode_cat048_tracks, encode_cat048_tracks
from radar_c2.protocol.packet import RadarPacket, crc16_ccitt
from radar_c2.protocol.packet_v2 import PKT_V2_SIZE, PacketType, RadarPacketV2
from radar_c2.scenario.generator import ScenarioGenerator
from radar_c2.scenario.loader import load_scenario
from radar_c2.tracking.kalman_tracker import KalmanTracker
from radar_c2.tracking.measurement import Measurement


def test_packet_v1_roundtrip():
    pkt = RadarPacket(1_000_000, 7, 12345.6, -120.5, 4096)
    raw = pkt.to_bytes()
    assert len(raw) == 20
    assert RadarPacket.from_bytes(raw).target_id == 7


def test_packet_v2_roundtrip():
    pkt = RadarPacketV2(
        timestamp_us=1_000_000,
        target_id=3,
        range_m=25000.0,
        velocity_mps=-80.0,
        azimuth_deg=135.5,
        altitude_m=9000.0,
        strength=5000,
        quality=200,
    )
    raw = pkt.to_bytes()
    assert len(raw) == PKT_V2_SIZE
    decoded = RadarPacketV2.from_bytes(raw)
    assert abs(decoded.azimuth_deg - 135.5) < 0.05
    assert decoded.packet_type == PacketType.TRACK


def test_kalman_tracker():
    kt = KalmanTracker()
    m = Measurement(0, 10000, 45, 100, 8000, 3000)
    kt.update([m], 0.05)
    assert len(kt.active_tracks()) == 1


def test_scenario_yaml_loader():
    path = Path("scenarios/default.yaml")
    if not path.exists():
        pytest.skip("scenario file missing")
    bundle = load_scenario(path)
    assert len(bundle.aircraft) >= 2
    assert bundle.geofence.radius_m > 0


def test_alert_engine():
    ae = AlertEngine(geofence=Geofence(center_x_m=0, center_y_m=0, radius_m=15000))
    alert = ae.check_track(1, 10000, 0)
    assert alert is not None


def test_adsb_fusion():
    gen = ScenarioGenerator(seed=1)
    corr = AdsbCorrelator()
    adsb = corr.synthesize_reports(gen.aircraft)
    assert len(adsb) == len(gen.aircraft)


def test_multi_radar():
    mr = MultiRadarFusion()
    m = [Measurement(0, 20000, 90, 50, 8000, 4000)]
    sec = mr.generate_secondary(0, m)
    fused = mr.fuse(m, sec)
    assert len(fused) >= len(m)


def test_metrics_engine():
    from radar_c2.tracking.ground_truth import GroundTruthTrack

    me = MetricsEngine()
    truth = {1: GroundTruthTrack(1, 10000, 45, 100, 4000)}
    tracks = [
        RadarPacketV2(0, 1, 10050, 98, 45, 8000, 4000)
    ]
    m = me.compute(truth, tracks)
    assert m.truth_count == 1


def test_asterix_roundtrip():
    pkts = [RadarPacketV2(0, 1, 15000, 120, 30, 9000, 5000)]
    blob = encode_cat048_tracks(pkts)
    tracks = decode_cat048_tracks(blob)
    assert len(tracks) == 1


def test_simulation_engine_step():
    engine = SimulationEngine(RadarConfig.from_profile("dev"))
    engine.start()
    frame = engine.step_once()
    engine.stop()
    assert frame.timestamp_us > 0


def test_monte_carlo_short():
    result = run_monte_carlo(runs=2, duration_s=0.5, seed_base=1)
    assert result.runs == 2


def test_config_profile_loads():
    cfg = RadarConfig.from_profile("dev")
    assert cfg.profile == "dev"
    assert cfg.scenario_file is not None
    assert cfg.scenario_file.exists()
    assert cfg.detection_threshold == 0.20


def test_config_works_from_any_cwd(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    cfg = RadarConfig.from_profile("demo")
    assert cfg.scenario_file.exists()
    assert cfg.enable_multi_radar is True


def test_jamming_preserves_real_targets():
    from radar_c2.scenario.threats import ThreatModel
    from radar_c2.bridge.fpga_sim import FpgaSimulator
    from radar_c2.scenario.aircraft import Aircraft

    sim = FpgaSimulator(
        RadarConfig(scenario_seed=1, detection_threshold=0.01),
        threats=ThreatModel(ecm_enabled=True, jamming_probability=1.0, false_target_count=2),
    )
    ac = [Aircraft(1, 10000, 0, 120, 0)]  # radial motion → high aspect / detection rate
    for _ in range(20):
        m = sim.process_frame(1000, ac)
    real = [x for x in m if x.sensor_id == 0]
    assert len(real) >= 1


def test_ethernet_bridge_v2():
    from radar_c2.bridge.ethernet_sim import SimulatedEthernetBridge
    from radar_c2.protocol.packet_v2 import RadarPacketV2

    b = SimulatedEthernetBridge()
    b.open()
    pkt = RadarPacketV2(0, 1, 5000, 80, 90, 8000, 1000)
    b.send(pkt)
    b.close()


def test_operator_state():
    from radar_c2.ops.operator_state import OperatorState
    from radar_c2.tracking.track_manager import TrackManager

    op = OperatorState()
    tm = TrackManager()
    tid = op.init_track(10000, 45, tm)
    assert tid >= 1
    op.tag_track(tid, "hostile")
    assert op.effective_classification(tid, "unknown") == "hostile"


def test_alert_workflow():
    from radar_c2.ops.alert_workflow import AlertWorkflow
    from radar_c2.ops.alerts import Alert

    wf = AlertWorkflow()
    alerts = [Alert(1, "test", "critical", 1000, 90)]
    wf.sync_alerts(alerts)
    assert wf.ack(1, "test")
    assert any(h.state == "acked" for h in wf.history)


def test_intercept_eta():
    from radar_c2.analysis.intercept import compute_intercept

    info = compute_intercept(1, 15000, 0, -200, 0, (0, 0), 12000)
    assert info.geofence_eta_s is not None
    assert info.geofence_eta_s >= 0


def test_fpga_sector_mti():
    from radar_c2.bridge.fpga_sim import FpgaSimulator
    from radar_c2.config import RadarConfig
    from radar_c2.scenario.aircraft import Aircraft

    cfg = RadarConfig.from_profile("dev")
    sim = FpgaSimulator(cfg)
    sim.sector_start_deg = 0
    sim.sector_end_deg = 90
    sim.mti_enabled = True
    sim.mti_blind_speed_mps = 5.0
    ac = [Aircraft(1, 10000, 120, 1, 0)]  # outside sector
    m = sim.process_frame(0, ac)
    assert len(m) == 0
