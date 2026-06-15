#!/usr/bin/env python3
"""Listen for ASTERIX Cat 048 UDP packets from the Radar C2 export stream.

Usage:
  1. Start the dashboard: make serve  (or docker compose up)
  2. Enable "ASTERIX UDP :8600" in the Integration panel
  3. Run: python tools/asterix_listener.py

Requires backend on PYTHONPATH for decode helpers:
  cd backend && PYTHONPATH=. python ../tools/asterix_listener.py
"""

from __future__ import annotations

import argparse
import socket
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from radar_c2.protocol.asterix import decode_cat048_tracks  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="ASTERIX Cat 048 UDP listener")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8600)
    args = parser.parse_args()

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((args.host, args.port))
    print(f"Listening for ASTERIX UDP on {args.host}:{args.port} (Ctrl+C to stop)")

    count = 0
    try:
        while True:
            data, addr = sock.recvfrom(65535)
            count += 1
            try:
                tracks = decode_cat048_tracks(data)
                print(f"[{count}] {addr[0]}:{addr[1]} — {len(tracks)} track(s)")
                for t in tracks[:5]:
                    print(f"    id={t.track_number} range={t.range_m:.0f}m az={t.azimuth_deg:.1f}°")
            except Exception as exc:
                print(f"[{count}] {addr[0]}:{addr[1]} — decode error: {exc} ({len(data)} bytes)")
    except KeyboardInterrupt:
        print(f"\nStopped after {count} datagram(s).")


if __name__ == "__main__":
    main()
