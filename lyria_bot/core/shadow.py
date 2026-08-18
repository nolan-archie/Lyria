"""Shadow trading compares production candidates with hypothetical fills."""
from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
import json


@dataclass(frozen=True)
class ShadowDecision:
    symbol: str
    verdict: str
    confidence: float
    proposed_price: float
    observed_price: float | None = None
    created_at: str = ""

    def __post_init__(self):
        if not self.created_at:
            object.__setattr__(self, "created_at", datetime.now(timezone.utc).isoformat())


class ShadowLedger:
    def __init__(self, path: str | Path = "shadow_decisions.jsonl"):
        self.path = Path(path)

    def record(self, decision: ShadowDecision) -> None:
        with self.path.open("a", encoding="utf-8") as output:
            output.write(json.dumps(asdict(decision), sort_keys=True) + "\n")
