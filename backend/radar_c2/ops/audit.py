"""Structured JSON audit logging."""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional


class AuditLogger:
    def __init__(self, log_dir: Path) -> None:
        self.log_dir = log_dir
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.session_id = uuid.uuid4().hex[:12]
        self._path = self.log_dir / f"session_{self.session_id}.jsonl"
        self._logger = logging.getLogger("radar_c2.audit")

    def event(self, kind: str, payload: Optional[Dict[str, Any]] = None) -> None:
        record = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "session": self.session_id,
            "kind": kind,
            "payload": payload or {},
        }
        with self._path.open("a") as f:
            f.write(json.dumps(record) + "\n")
        self._logger.info("%s %s", kind, payload)
