"""Minimal ASTERIX CAT048-style track report encoder (demonstration subset)."""

from __future__ import annotations

import struct
from dataclasses import dataclass
from typing import List

from radar_c2.protocol.packet_v2 import RadarPacketV2

CAT048 = 0x30


@dataclass
class AsterixTrack:
    track_number: int
    range_m: float
    azimuth_deg: float
    velocity_mps: float


def encode_cat048_tracks(packets: List[RadarPacketV2]) -> bytes:
    """Encode simplified ASTERIX CAT048 blob for export."""
    parts = bytearray()
    for pkt in packets:
        # FSPEC + minimal track item (demo layout, not full spec)
        fspec = bytes([0xE0, 0x00])
        trk = struct.pack(
            ">HfHh",
            pkt.target_id & 0xFFFF,
            pkt.range_m,
            int(pkt.azimuth_deg * 128) & 0xFFFF,
            int(pkt.velocity_mps * 10),
        )
        record_len = len(fspec) + len(trk)
        record = bytes([CAT048, record_len]) + fspec + trk
        parts.extend(record)
    return bytes(parts)


def decode_cat048_tracks(data: bytes) -> List[AsterixTrack]:
    tracks: List[AsterixTrack] = []
    i = 0
    while i + 2 < len(data):
        if data[i] != CAT048:
            break
        length = data[i + 1]
        end = i + 2 + length
        if end > len(data):
            break
        payload = data[i + 2 : end]
        if len(payload) >= 12:
            tid, rng, az, vel = struct.unpack_from(">HfHh", payload, 2)
            tracks.append(
                AsterixTrack(
                    track_number=tid,
                    range_m=rng,
                    azimuth_deg=az / 128.0,
                    velocity_mps=vel / 10.0,
                )
            )
        i = end
    return tracks
