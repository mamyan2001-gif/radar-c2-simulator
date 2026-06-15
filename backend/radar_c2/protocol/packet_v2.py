"""Protocol v2: azimuth, altitude, quality, packet types."""

from __future__ import annotations

import struct
from dataclasses import dataclass
from enum import IntEnum

from radar_c2.protocol.packet import crc16_ccitt

PKT_MAGIC = 0xA5C3
PKT_VERSION = 0x02
PKT_V2_SIZE = 28
PKT_BODY_FMT = ">HBBIHiiHHHBB"
PKT_V2_FMT = ">HBBIHiiHHHBBH"
AZIMUTH_FRAC = 8
ALTITUDE_FRAC = 8
RANGE_FRAC = 16
VELOCITY_FRAC = 8


class PacketType(IntEnum):
    TRACK = 0
    DETECTION = 1
    STATUS = 2
    HEARTBEAT = 3


@dataclass(frozen=True)
class RadarPacketV2:
    timestamp_us: int
    target_id: int
    range_m: float
    velocity_mps: float
    azimuth_deg: float
    altitude_m: float
    strength: int
    quality: int = 128
    packet_type: PacketType = PacketType.TRACK

    def to_bytes(self) -> bytes:
        body = struct.pack(
            PKT_BODY_FMT,
            PKT_MAGIC,
            PKT_VERSION,
            int(self.packet_type),
            self.timestamp_us & 0xFFFFFFFF,
            self.target_id & 0xFFFF,
            int(self.range_m * (1 << RANGE_FRAC)),
            int(self.velocity_mps * (1 << VELOCITY_FRAC)),
            int(self.azimuth_deg * (1 << AZIMUTH_FRAC)) & 0xFFFF,
            int(self.altitude_m / 10) & 0xFFFF,
            self.strength & 0xFFFF,
            self.quality & 0xFF,
            0,
        )
        return body + struct.pack(">H", crc16_ccitt(body))

    @classmethod
    def from_bytes(cls, data: bytes) -> "RadarPacketV2":
        if len(data) != PKT_V2_SIZE:
            raise ValueError(f"expected {PKT_V2_SIZE} bytes, got {len(data)}")
        fields = struct.unpack(PKT_V2_FMT, data)
        magic, ver, ptype, ts, tid, rq, vq, aq, altq, strength, quality, _, crc = fields
        if magic != PKT_MAGIC or ver != PKT_VERSION:
            raise ValueError("bad magic or version")
        body = data[:26]
        if crc16_ccitt(body) != crc:
            raise ValueError("CRC mismatch")
        return cls(
            timestamp_us=ts,
            target_id=tid,
            range_m=rq / (1 << RANGE_FRAC),
            velocity_mps=vq / (1 << VELOCITY_FRAC),
            azimuth_deg=aq / (1 << AZIMUTH_FRAC),
            altitude_m=altq * 10.0,
            strength=strength,
            quality=quality,
            packet_type=PacketType(ptype),
        )
