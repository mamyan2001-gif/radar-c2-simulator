"""Live ASTERIX UDP and webhook export."""

from __future__ import annotations

import json
import socket
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Dict, Optional


@dataclass
class ExportStreamer:
    asterix_udp_enabled: bool = False
    asterix_udp_host: str = "127.0.0.1"
    asterix_udp_port: int = 8600
    json_feed_enabled: bool = False
    webhook_url: str = ""
    _sock: Optional[socket.socket] = field(default=None, repr=False)
    last_json: Dict[str, Any] = field(default_factory=dict)
    packets_sent: int = 0
    webhook_sent: int = 0
    webhook_errors: int = 0

    def configure(
        self,
        asterix_udp_enabled: Optional[bool] = None,
        asterix_udp_host: Optional[str] = None,
        asterix_udp_port: Optional[int] = None,
        json_feed_enabled: Optional[bool] = None,
        webhook_url: Optional[str] = None,
    ) -> None:
        if asterix_udp_enabled is not None:
            self.asterix_udp_enabled = asterix_udp_enabled
        if asterix_udp_host is not None:
            self.asterix_udp_host = asterix_udp_host
        if asterix_udp_port is not None:
            self.asterix_udp_port = int(asterix_udp_port)
        if json_feed_enabled is not None:
            self.json_feed_enabled = json_feed_enabled
        if webhook_url is not None:
            self.webhook_url = webhook_url

    def _ensure_sock(self) -> socket.socket:
        if self._sock is None:
            self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        return self._sock

    def send_asterix(self, blob: bytes) -> None:
        if not self.asterix_udp_enabled or not blob:
            return
        try:
            self._ensure_sock().sendto(blob, (self.asterix_udp_host, self.asterix_udp_port))
            self.packets_sent += 1
        except OSError:
            pass

    def publish_json(self, payload: Dict[str, Any]) -> None:
        if self.json_feed_enabled:
            self.last_json = payload

    def get_json_snapshot(self) -> Dict[str, Any]:
        return dict(self.last_json)

    def webhook_alert(self, alert: Dict[str, Any]) -> None:
        if not self.webhook_url:
            return
        try:
            req = urllib.request.Request(
                self.webhook_url,
                data=json.dumps(alert).encode(),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            urllib.request.urlopen(req, timeout=2)
            self.webhook_sent += 1
        except (urllib.error.URLError, OSError, TimeoutError):
            self.webhook_errors += 1

    def close(self) -> None:
        if self._sock:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None
