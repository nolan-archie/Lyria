"""Append-only SQLite audit trail for decisions, orders, and model calls."""
from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd


class AuditStore:
    def __init__(self, path: str | Path = "lyria_audit.sqlite3"):
        self.path = Path(path)
        self._initialize()

    def _initialize(self) -> None:
        with closing(sqlite3.connect(self.path)) as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS audit_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL,
                event_type TEXT NOT NULL, correlation_id TEXT, payload TEXT NOT NULL
            )""")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_audit_events_type_time ON audit_events(event_type, created_at)")
            conn.commit()

    def record(self, event_type: str, payload: dict[str, Any], correlation_id: str | None = None) -> None:
        with closing(sqlite3.connect(self.path)) as conn:
            conn.execute("INSERT INTO audit_events(created_at, event_type, correlation_id, payload) VALUES (?, ?, ?, ?)", (
                datetime.now(timezone.utc).isoformat(), event_type, correlation_id,
                json.dumps(payload, default=str, sort_keys=True),
            ))
            conn.commit()

    def recent(self, limit: int = 100) -> list[dict[str, Any]]:
        with closing(sqlite3.connect(self.path)) as conn:
            rows = conn.execute("SELECT created_at, event_type, correlation_id, payload FROM audit_events ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [{"created_at": row[0], "event_type": row[1], "correlation_id": row[2], "payload": json.loads(row[3])} for row in rows]

    def analysis_feature_history(self, limit: int = 1000) -> pd.DataFrame:
        """Extract recorded feature snapshots for scheduled drift analysis."""
        rows = []
        for event in reversed(self.recent(limit)):
            if event["event_type"] != "analysis_completed":
                continue
            features = event["payload"].get("features")
            if isinstance(features, dict):
                rows.append(features | {"recorded_at": event["created_at"]})
        return pd.DataFrame(rows)
