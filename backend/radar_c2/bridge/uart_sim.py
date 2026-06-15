"""In-memory UART byte stream simulation."""

from __future__ import annotations

from collections import deque
from typing import Deque, Iterable, Optional

from radar_c2.bridge.base import CommBridge
from radar_c2.protocol.packet_v2 import PKT_V2_SIZE, RadarPacketV2


class SimulatedUartBridge(CommBridge):
    def __init__(self) -> None:
        self._rx: Deque[bytes] = deque()
        self._tx: Deque[bytes] = deque()

    def open(self) -> None:
        self._rx.clear()
        self._tx.clear()

    def close(self) -> None:
        pass

    def send(self, packet: RadarPacketV2) -> None:
        raw = packet.to_bytes()
        self._tx.append(raw)
        self._rx.append(raw)

    def receive(self) -> Optional[RadarPacketV2]:
        if not self._rx:
            return None
        return RadarPacketV2.from_bytes(self._rx.popleft())

    def poll(self) -> Iterable[RadarPacketV2]:
        while self._rx:
            yield RadarPacketV2.from_bytes(self._rx.popleft())

    @property
    def tx_log(self) -> Deque[bytes]:
        return self._tx
