"""File-based liveness protocol shared by the trading process and watchdog."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path


class Heartbeat:
    def __init__(self, path: str | Path = "lyria_heartbeat.json"):
        self.path = Path(path)

    def beat(self, state: str = "healthy") -> None:
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps({"timestamp": datetime.now(timezone.utc).isoformat(), "pid": os.getpid(), "state": state}))
        temporary.replace(self.path)

    def age_seconds(self) -> float | None:
        try:
            timestamp = json.loads(self.path.read_text())["timestamp"]
            return max(0.0, (datetime.now(timezone.utc) - datetime.fromisoformat(timestamp)).total_seconds())
        except (FileNotFoundError, KeyError, ValueError, json.JSONDecodeError):
            return None
