"""Track history recorder for replay."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, List

from radar_c2.analysis.metrics import FrameMetrics
from radar_c2.protocol.packet_v2 import RadarPacketV2
from radar_c2.tracking.measurement import Measurement


class TrackRecorder:
    def __init__(self, output_dir: Path) -> None:
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self._frames: List[Dict[str, Any]] = []

    def record(
        self,
        timestamp_us: int,
        tracks: List[RadarPacketV2],
        measurements: List[Measurement] | None = None,
        metrics: FrameMetrics | None = None,
        alerts: list | None = None,
    ) -> None:
        self._frames.append(
            {
                "timestamp_us": timestamp_us,
                "tracks": [
                    {
                        "target_id": p.target_id,
                        "range_m": p.range_m,
                        "velocity_mps": p.velocity_mps,
                        "azimuth_deg": p.azimuth_deg,
                        "altitude_m": p.altitude_m,
                        "strength": p.strength,
                        "quality": p.quality,
                    }
                    for p in tracks
                ],
                "measurements": [
                    {
                        "range_m": m.range_m,
                        "azimuth_deg": m.azimuth_deg,
                        "velocity_mps": m.radial_velocity_mps,
                        "altitude_m": m.altitude_m,
                        "strength": m.strength,
                    }
                    for m in (measurements or [])
                ],
                "metrics": asdict(metrics) if metrics else {},
                "alerts": [
                    {"track_id": a.track_id, "message": a.message, "severity": a.severity}
                    for a in (alerts or [])
                ],
            }
        )

    def save(self, name: str = "session.json") -> Path:
        path = self.output_dir / name
        path.write_text(json.dumps(self._frames, indent=2))
        return path

    @property
    def frame_count(self) -> int:
        return len(self._frames)
