"""Hardware UART bridge for FPGA HIL."""

from __future__ import annotations

from typing import Iterable, Optional

from radar_c2.bridge.base import CommBridge
from radar_c2.protocol.packet_v2 import PKT_V2_SIZE, RadarPacketV2


class HardwareUartBridge(CommBridge):
    def __init__(self, port: str = "/dev/ttyUSB0", baud: int = 115_200) -> None:
        self.port = port
        self.baud = baud
        self._ser = None

    def open(self) -> None:
        try:
            import serial
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError("pyserial required for UART HIL") from exc
        self._ser = serial.Serial(self.port, self.baud, timeout=0.05)

    def close(self) -> None:
        if self._ser and self._ser.is_open:
            self._ser.close()
        self._ser = None

    def send(self, packet: RadarPacketV2) -> None:
        if not self._ser:
            raise RuntimeError("UART not open")
        self._ser.write(packet.to_bytes())

    def receive(self) -> Optional[RadarPacketV2]:
        if not self._ser:
            return None
        raw = self._ser.read(PKT_V2_SIZE)
        if len(raw) != PKT_V2_SIZE:
            return None
        return RadarPacketV2.from_bytes(raw)

    def poll(self) -> Iterable[RadarPacketV2]:
        while True:
            pkt = self.receive()
            if pkt is None:
                break
            yield pkt
