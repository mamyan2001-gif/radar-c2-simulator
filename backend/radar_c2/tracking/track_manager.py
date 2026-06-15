"""Track lifecycle manager wrapping Kalman tracker."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

from radar_c2.protocol.packet_v2 import PacketType, RadarPacketV2
from radar_c2.tracking.kalman_tracker import KalmanTracker, TrackState
from radar_c2.tracking.measurement import Measurement


@dataclass
class TrackManager:
    tracker: KalmanTracker = field(default_factory=KalmanTracker)

    def reset(self) -> None:
        self.tracker.tracks.clear()
        self.tracker._next_id = 1

    def process(self, timestamp_us: int, measurements: List[Measurement], dt_s: float) -> List[TrackState]:
        self.tracker.update(measurements, dt_s)
        return self.tracker.active_tracks()

    def to_packets(self, timestamp_us: int, tracks: List[TrackState]) -> List[RadarPacketV2]:
        return [
            RadarPacketV2(
                timestamp_us=timestamp_us,
                target_id=t.track_id,
                range_m=t.range_m,
                velocity_mps=t.radial_velocity_mps,
                azimuth_deg=t.azimuth_deg,
                altitude_m=t.altitude_m,
                strength=t.strength,
                quality=t.quality,
                packet_type=PacketType.TRACK,
            )
            for t in tracks
        ]
