"""API / WebSocket payload models."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class TruthTarget(BaseModel):
    aircraft_id: int
    range_m: float
    azimuth_deg: float
    radial_velocity_mps: float
    strength: int
    altitude_m: float = 8000.0
    x_m: float = 0.0
    y_m: float = 0.0
    vx_mps: float = 0.0
    vy_mps: float = 0.0


class TrackTarget(BaseModel):
    target_id: int
    range_m: float
    velocity_mps: float
    azimuth_deg: float
    altitude_m: float
    strength: int
    quality: int = 128
    x_m: float = 0.0
    y_m: float = 0.0
    vx_mps: float = 0.0
    vy_mps: float = 0.0
    heading_deg: float = 0.0
    classification: str = "unknown"
    coasting: bool = False
    callsign: str = ""
    in_geofence: bool = False
    held: bool = False
    confirmed: bool = True
    cpa_range_m: float = 0.0
    cpa_time_s: float = 0.0
    geofence_eta_s: Optional[float] = None
    operator_tagged: bool = False


class MeasurementTarget(BaseModel):
    range_m: float
    azimuth_deg: float
    velocity_mps: float
    altitude_m: float
    strength: int
    sensor_id: int = 0


class AlertPayload(BaseModel):
    track_id: int
    message: str
    severity: str
    range_m: float = 0.0
    azimuth_deg: float = 0.0
    state: str = "active"
    alert_key: str = ""


class MetricsPayload(BaseModel):
    range_rmse_m: float = 0.0
    velocity_rmse_mps: float = 0.0
    detection_rate: float = 0.0
    track_count: int = 0
    truth_count: int = 0


class GeofencePayload(BaseModel):
    center_x_m: float = 0.0
    center_y_m: float = 0.0
    radius_m: float = 10_000.0
    label: str = "GEOFENCE"


class EnvironmentPayload(BaseModel):
    clutter_level: float = 0.15
    weather_attenuation_db: float = 0.0
    rain_enabled: bool = False
    rain_center_x_m: float = 0.0
    rain_center_y_m: float = 0.0
    rain_radius_m: float = 5000.0
    rain_attenuation_db: float = 6.0


class ThreatPayload(BaseModel):
    ecm_enabled: bool = False
    false_target_count: int = 0
    jamming_probability: float = 0.0
    jamming_active: bool = False


class SystemStatusPayload(BaseModel):
    mode: str = "SEARCH"
    comm_mode: str = "sim"
    profile: str = "dev"
    scenario_name: str = ""
    recording: bool = True
    scan_rpm: float = 12.0
    sector_start_deg: float = 0.0
    sector_end_deg: float = 360.0
    pri_us: float = 410.0
    sample_rate_mhz: float = 10.0
    detection_threshold: float = 0.25
    enable_adsb_fusion: bool = True
    enable_multi_radar: bool = False
    mti_enabled: bool = True
    stc_enabled: bool = True
    cfar_pfa: float = 1e-4
    track_init_m: int = 2
    track_init_n: int = 3
    mti_blind_speed_mps: float = 2.0
    asterix_udp_enabled: bool = False
    json_feed_enabled: bool = False
    hooked_track_id: Optional[int] = None
    operator_role: str = "controller"


class MarkPayload(BaseModel):
    mark_id: int
    label: str
    x_m: float
    y_m: float
    range_m: float
    azimuth_deg: float


class GuardZonePayload(BaseModel):
    zone_id: int
    center_x_m: float
    center_y_m: float
    radius_m: float
    label: str = "GUARD"


class HilStatusPayload(BaseModel):
    comm_mode: str = "sim"
    packets_tx: int = 0
    packets_rx: int = 0
    fpga_latency_us: float = 0.0
    last_jammed: bool = False
    uart_port: str = ""
    bridge_status: str = "OK"


class MonteCarloResultPayload(BaseModel):
    runs: int
    avg_range_rmse_m: float
    avg_detection_rate: float
    per_run: List[Dict[str, Any]] = Field(default_factory=list)
    status: str = "complete"


class FusionCorrelationPayload(BaseModel):
    track_id: int
    adsb_icao: Optional[int] = None
    callsign: str = ""
    correlated: bool = False
    source: str = "radar"


class AuditEventPayload(BaseModel):
    ts: str
    kind: str
    payload: Dict[str, Any] = Field(default_factory=dict)


class FramePayload(BaseModel):
    timestamp_us: int
    max_range_m: float = 50_000.0
    display_range_m: float = 15_000.0
    sweep_azimuth_deg: float = 0.0
    truth: List[TruthTarget] = Field(default_factory=list)
    tracks: List[TrackTarget] = Field(default_factory=list)
    measurements: List[MeasurementTarget] = Field(default_factory=list)
    alerts: List[AlertPayload] = Field(default_factory=list)
    metrics: MetricsPayload = Field(default_factory=MetricsPayload)
    geofence: Optional[GeofencePayload] = None
    environment: Optional[EnvironmentPayload] = None
    threats: Optional[ThreatPayload] = None
    system: Optional[SystemStatusPayload] = None
    fusion: List[FusionCorrelationPayload] = Field(default_factory=list)
    audit_tail: List[AuditEventPayload] = Field(default_factory=list)
    replay_index: Optional[int] = None
    replay_total: Optional[int] = None
    marks: List[MarkPayload] = Field(default_factory=list)
    guard_zones: List[GuardZonePayload] = Field(default_factory=list)
    hil: Optional[HilStatusPayload] = None
    alert_history: List[AlertPayload] = Field(default_factory=list)


class SimStartRequest(BaseModel):
    duration_s: float = 0
    dt: float = 0.05
    seed: int = 42
    max_range_m: float = 50_000.0
    profile: str = "dev"
    scenario_file: Optional[str] = None


class SimConfigUpdate(BaseModel):
    detection_threshold: Optional[float] = None
    mti_enabled: Optional[bool] = None
    sector_start_deg: Optional[float] = None
    sector_end_deg: Optional[float] = None
    stc_enabled: Optional[bool] = None
    cfar_pfa: Optional[float] = None
    track_init_m: Optional[int] = None
    track_init_n: Optional[int] = None
    mti_blind_speed_mps: Optional[float] = None
    asterix_udp_enabled: Optional[bool] = None
    asterix_udp_host: Optional[str] = None
    asterix_udp_port: Optional[int] = None
    json_feed_enabled: Optional[bool] = None
    webhook_url: Optional[str] = None


class TrackActionRequest(BaseModel):
    track_id: Optional[int] = None
    action: str
    classification: Optional[str] = None
    held: Optional[bool] = None
    range_m: Optional[float] = None
    azimuth_deg: Optional[float] = None


class MarkRequest(BaseModel):
    range_m: float
    azimuth_deg: float
    label: str = "MARK"


class GuardZoneRequest(BaseModel):
    center_x_m: float
    center_y_m: float
    radius_m: float
    label: str = "GUARD"


class AlertActionRequest(BaseModel):
    track_id: int
    message: str
    action: str = "ack"
    operator_id: str = "OP1"


class ScenarioSaveRequest(BaseModel):
    name: str
    data: Dict[str, Any]


class RoleHeader(BaseModel):
    role: str = "controller"
    operator_id: str = "OP1"


class SimStatus(BaseModel):
    running: bool
    timestamp_us: int = 0
    frame_count: int = 0
    profile: str = "dev"
    scenario_name: str = ""
