"""Replay recorded track sessions."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Iterator, List, Tuple

from radar_c2.protocol.packet_v2 import PacketType, RadarPacketV2


class TrackPlayer:
    def __init__(self, session_path: Path) -> None:
        self.session_path = session_path
        self._frames: List[Dict[str, Any]] = json.loads(session_path.read_text())

    def __len__(self) -> int:
        return len(self._frames)

    def frames(self) -> Iterator[Tuple[int, List[RadarPacketV2], Dict[str, Any]]]:
        for frame in self._frames:
            ts = int(frame["timestamp_us"])
            packets = [
                RadarPacketV2(
                    timestamp_us=ts,
                    target_id=t["target_id"],
                    range_m=t["range_m"],
                    velocity_mps=t["velocity_mps"],
                    azimuth_deg=t.get("azimuth_deg", 0),
                    altitude_m=t.get("altitude_m", 0),
                    strength=t["strength"],
                    quality=t.get("quality", 128),
                    packet_type=PacketType.TRACK,
                )
                for t in frame["tracks"]
            ]
            yield ts, packets, frame
