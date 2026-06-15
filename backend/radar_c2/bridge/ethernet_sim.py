"""UDP-based Ethernet bridge simulation."""

from __future__ import annotations

import socket
from typing import Iterable, Optional

from radar_c2.bridge.base import CommBridge
from radar_c2.protocol.packet_v2 import PKT_V2_SIZE, RadarPacketV2


class SimulatedEthernetBridge(CommBridge):
    def __init__(self, host: str = "127.0.0.1", port: int = 9000) -> None:
        self.host = host
        self.port = port
        self._sock: Optional[socket.socket] = None
        self._bound = False

    def open(self) -> None:
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind((self.host, self.port))
        self._sock.setblocking(False)
        self._bound = True

    def close(self) -> None:
        if self._sock:
            self._sock.close()
            self._sock = None
        self._bound = False

    def send(self, packet: RadarPacketV2) -> None:
        if not self._sock:
            raise RuntimeError("bridge not open")
        self._sock.sendto(packet.to_bytes(), (self.host, self.port))

    def receive(self) -> Optional[RadarPacketV2]:
        if not self._sock:
            return None
        try:
            data, _ = self._sock.recvfrom(PKT_V2_SIZE)
        except BlockingIOError:
            return None
        if len(data) != PKT_V2_SIZE:
            return None
        return RadarPacketV2.from_bytes(data)

    def poll(self) -> Iterable[RadarPacketV2]:
        while True:
            pkt = self.receive()
            if pkt is None:
                break
            yield pkt
