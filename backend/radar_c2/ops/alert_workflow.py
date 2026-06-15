"""Alert acknowledgment workflow with history."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Literal, Optional

AlertState = Literal["active", "acked", "investigating", "cleared"]


@dataclass
class AlertRecord:
    alert_key: str
    track_id: int
    message: str
    severity: str
    state: AlertState
    range_m: float = 0.0
    azimuth_deg: float = 0.0
    created_ts: str = ""
    updated_ts: str = ""
    operator_id: str = ""


@dataclass
class AlertWorkflow:
    _states: Dict[str, AlertState] = field(default_factory=dict)
    history: List[AlertRecord] = field(default_factory=list)

    def reset(self) -> None:
        self._states.clear()
        self.history.clear()

    @staticmethod
    def key(track_id: int, message: str) -> str:
        return f"{track_id}:{message}"

    def sync_alerts(
        self,
        alerts: list,
        operator_id: str = "OP1",
    ) -> List[AlertRecord]:
        active_keys = set()
        out: List[AlertRecord] = []
        now = datetime.now(timezone.utc).isoformat()

        for a in alerts:
            k = self.key(a.track_id, a.message)
            active_keys.add(k)
            if k not in self._states:
                self._states[k] = "active"
                self.history.append(
                    AlertRecord(
                        alert_key=k,
                        track_id=a.track_id,
                        message=a.message,
                        severity=a.severity,
                        state="active",
                        range_m=a.range_m,
                        azimuth_deg=a.azimuth_deg,
                        created_ts=now,
                        updated_ts=now,
                        operator_id=operator_id,
                    )
                )
            state = self._states[k]
            if state == "cleared":
                continue
            rec = next((h for h in reversed(self.history) if h.alert_key == k), None)
            if rec:
                out.append(rec)

        for k in list(self._states.keys()):
            if k not in active_keys and self._states[k] not in ("cleared",):
                self._states[k] = "cleared"
                for h in reversed(self.history):
                    if h.alert_key == k:
                        h.state = "cleared"
                        h.updated_ts = now
                        break
        return out

    def ack(self, track_id: int, message: str, operator_id: str = "OP1") -> bool:
        k = self.key(track_id, message)
        if k not in self._states:
            return False
        self._set(k, "acked", operator_id)
        return True

    def ack_all(self, alerts: list, operator_id: str = "OP1") -> int:
        n = 0
        for a in alerts:
            if self.ack(a.track_id, a.message, operator_id):
                n += 1
        return n

    def investigate(self, track_id: int, message: str, operator_id: str = "OP1") -> bool:
        k = self.key(track_id, message)
        if k not in self._states:
            return False
        self._set(k, "investigating", operator_id)
        return True

    def clear(self, track_id: int, message: str, operator_id: str = "OP1") -> bool:
        k = self.key(track_id, message)
        if k not in self._states:
            return False
        self._set(k, "cleared", operator_id)
        return True

    def _set(self, k: str, state: AlertState, operator_id: str) -> None:
        self._states[k] = state
        now = datetime.now(timezone.utc).isoformat()
        for h in reversed(self.history):
            if h.alert_key == k:
                h.state = state
                h.updated_ts = now
                h.operator_id = operator_id
                break

    def visible_alerts(self) -> List[AlertRecord]:
        return [h for h in self.history if h.state in ("active", "acked", "investigating")][-50:]
