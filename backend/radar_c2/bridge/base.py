"""Communication bridge abstractions."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Iterable, Optional

from radar_c2.protocol.packet_v2 import RadarPacketV2


class CommBridge(ABC):
    @abstractmethod
    def open(self) -> None: ...

    @abstractmethod
    def close(self) -> None: ...

    @abstractmethod
    def send(self, packet: RadarPacketV2) -> None: ...

    @abstractmethod
    def receive(self) -> Optional[RadarPacketV2]: ...

    @abstractmethod
    def poll(self) -> Iterable[RadarPacketV2]: ...
