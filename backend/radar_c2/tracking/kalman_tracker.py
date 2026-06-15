"""Constant-velocity Kalman tracker (2D Cartesian)."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import numpy as np

from radar_c2.tracking.association import associate_measurements
from radar_c2.tracking.measurement import Measurement


@dataclass
class TrackState:
    track_id: int
    x_m: float
    y_m: float
    vx_mps: float
    vy_mps: float
    altitude_m: float = 0.0
    strength: int = 0
    quality: int = 128
    coast_count: int = 0
    hits: int = 0
    last_x_m: float = 0.0
    last_y_m: float = 0.0
    has_history: bool = False
    held: bool = False
    operator_init: bool = False
    _P: np.ndarray = field(default_factory=lambda: np.eye(4) * 500.0, repr=False)

    @property
    def range_m(self) -> float:
        return math.hypot(self.x_m, self.y_m)

    @property
    def azimuth_deg(self) -> float:
        return math.degrees(math.atan2(self.y_m, self.x_m)) % 360

    @property
    def radial_velocity_mps(self) -> float:
        r = self.range_m
        if r < 1e-3:
            return 0.0
        return (self.vx_mps * self.x_m + self.vy_mps * self.y_m) / r


@dataclass
class KalmanTracker:
    max_coast: int = 8
    gate_m: float = 800.0
    tracks: Dict[int, TrackState] = field(default_factory=dict)
    _next_id: int = 1

    def reset(self) -> None:
        self.tracks.clear()
        self._next_id = 1

    def _apply_velocity_from_motion(self, track: TrackState, dt_s: float) -> None:
        if track.has_history and dt_s > 0:
            vx_est = (track.x_m - track.last_x_m) / dt_s
            vy_est = (track.y_m - track.last_y_m) / dt_s
            track.vx_mps = 0.6 * track.vx_mps + 0.4 * vx_est
            track.vy_mps = 0.6 * track.vy_mps + 0.4 * vy_est
        track.last_x_m = track.x_m
        track.last_y_m = track.y_m
        track.has_history = True

    def predict(self, dt_s: float) -> None:
        F = np.array(
            [[1, 0, dt_s, 0], [0, 1, 0, dt_s], [0, 0, 1, 0], [0, 0, 0, 1]],
            dtype=float,
        )
        Q = np.eye(4) * (dt_s * 10.0)
        for track in self.tracks.values():
            state = np.array([track.x_m, track.y_m, track.vx_mps, track.vy_mps])
            state = F @ state
            track.x_m, track.y_m, track.vx_mps, track.vy_mps = state
            track._P = F @ track._P @ F.T + Q
            track.coast_count += 1
            track.quality = max(0, track.quality - 8)

    def update(self, measurements: List[Measurement], dt_s: float) -> None:
        self.predict(dt_s)
        assigned, unassigned = associate_measurements(self.tracks, measurements, self.gate_m)

        H = np.array([[1, 0, 0, 0], [0, 1, 0, 0]], dtype=float)
        R = np.eye(2) * 400.0

        for tid, meas in assigned.items():
            track = self.tracks[tid]
            z = np.array(
                [
                    meas.range_m * math.cos(math.radians(meas.azimuth_deg)),
                    meas.range_m * math.sin(math.radians(meas.azimuth_deg)),
                ]
            )
            state = np.array([track.x_m, track.y_m, track.vx_mps, track.vy_mps])
            y = z - H @ state
            S = H @ track._P @ H.T + R
            K = track._P @ H.T @ np.linalg.inv(S)
            state = state + K @ y
            track._P = (np.eye(4) - K @ H) @ track._P
            track.x_m, track.y_m, track.vx_mps, track.vy_mps = state
            # Blend measured radial velocity into state
            rad = math.radians(meas.azimuth_deg)
            rv = meas.radial_velocity_mps
            track.vx_mps = 0.7 * track.vx_mps + 0.3 * rv * math.cos(rad)
            track.vy_mps = 0.7 * track.vy_mps + 0.3 * rv * math.sin(rad)
            self._apply_velocity_from_motion(track, dt_s)
            track.altitude_m = meas.altitude_m
            track.strength = meas.strength
            track.coast_count = 0
            track.hits += 1
            track.quality = min(255, track.quality + 40)

        # Coasting tracks still propagate via predict(); nudge from last velocity estimate
        for tid in set(self.tracks.keys()) - set(assigned.keys()):
            track = self.tracks[tid]
            if track.coast_count > 0 and track.has_history:
                self._apply_velocity_from_motion(track, dt_s)

        for meas in unassigned:
            tid = self._next_id
            self._next_id += 1
            x = meas.range_m * math.cos(math.radians(meas.azimuth_deg))
            y = meas.range_m * math.sin(math.radians(meas.azimuth_deg))
            rad = math.radians(meas.azimuth_deg)
            # Seed velocity from radial velocity so tracks move between updates
            vx = meas.radial_velocity_mps * math.cos(rad)
            vy = meas.radial_velocity_mps * math.sin(rad)
            self.tracks[tid] = TrackState(
                track_id=tid,
                x_m=x,
                y_m=y,
                vx_mps=vx,
                vy_mps=vy,
                altitude_m=meas.altitude_m,
                strength=meas.strength,
                quality=80,
                coast_count=0,
                hits=1,
                last_x_m=x,
                last_y_m=y,
                has_history=False,
            )

        stale = [tid for tid, t in self.tracks.items() if t.coast_count > self.max_coast and not t.held]
        for tid in stale:
            del self.tracks[tid]

    def drop_track(self, track_id: int) -> None:
        self.tracks.pop(track_id, None)

    def set_hold(self, track_id: int, held: bool) -> None:
        if track_id in self.tracks:
            self.tracks[track_id].held = held

    def init_track(self, x_m: float, y_m: float, vx_mps: float = 0.0, vy_mps: float = 0.0) -> int:
        tid = self._next_id
        self._next_id += 1
        self.tracks[tid] = TrackState(
            track_id=tid,
            x_m=x_m,
            y_m=y_m,
            vx_mps=vx_mps,
            vy_mps=vy_mps,
            quality=180,
            hits=99,
            operator_init=True,
            last_x_m=x_m,
            last_y_m=y_m,
            has_history=True,
        )
        return tid

    def active_tracks(self) -> List[TrackState]:
        return list(self.tracks.values())
