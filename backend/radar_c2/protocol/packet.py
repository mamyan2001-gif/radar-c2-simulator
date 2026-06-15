"""FPGA ↔ host binary packet protocol."""

from __future__ import annotations

import struct
from dataclasses import dataclass

PKT_MAGIC = 0xA5C3
PKT_SIZE = 20
PKT_FMT = ">HIHiiHH"  # magic, ts, id, range_q16, vel_q8, strength, crc
RANGE_FRAC = 16
VELOCITY_FRAC = 8


@dataclass(frozen=True)
class RadarPacket:
    timestamp_us: int
    target_id: int
    range_m: float
    velocity_mps: float
    strength: int

    def to_bytes(self) -> bytes:
        range_q = int(self.range_m * (1 << RANGE_FRAC))
        vel_q = int(self.velocity_mps * (1 << VELOCITY_FRAC))
        body = struct.pack(
            ">HIHiiH",
            PKT_MAGIC,
            self.timestamp_us & 0xFFFFFFFF,
            self.target_id & 0xFFFF,
            range_q,
            vel_q,
            self.strength & 0xFFFF,
        )
        crc = crc16_ccitt(body)
        return body + struct.pack(">H", crc)

    @classmethod
    def from_bytes(cls, data: bytes) -> "RadarPacket":
        if len(data) != PKT_SIZE:
            raise ValueError(f"expected {PKT_SIZE} bytes, got {len(data)}")
        magic, ts, tid, range_q, vel_q, strength, crc = struct.unpack(PKT_FMT, data)
        if magic != PKT_MAGIC:
            raise ValueError(f"bad magic 0x{magic:04X}")
        body = data[:18]
        if crc16_ccitt(body) != crc:
            raise ValueError("CRC mismatch")
        return cls(
            timestamp_us=ts,
            target_id=tid,
            range_m=range_q / (1 << RANGE_FRAC),
            velocity_mps=vel_q / (1 << VELOCITY_FRAC),
            strength=strength,
        )


def crc16_ccitt(data: bytes, init: int = 0xFFFF) -> int:
    crc = init
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc
