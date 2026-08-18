"""Execution quality models usable in backtests and paper/shadow mode."""
from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter


@dataclass(frozen=True)
class ExecutionEstimate:
    fill_price: float
    slippage_points: float
    latency_ms: float
    accepted: bool
    reason: str = ""


def estimate_fill(*, side: str, mid_price: float, spread_points: float, point: float, volatility_points: float = 0.0, participation: float = 0.0, latency_ms: float = 0.0, max_slippage_points: float = 10.0) -> ExecutionEstimate:
    """Conservative spread + volatility + participation impact estimate."""
    slippage = spread_points / 2 + volatility_points * .15 + max(0, participation) * spread_points * 2
    if slippage > max_slippage_points:
        return ExecutionEstimate(mid_price, slippage, latency_ms, False, "estimated slippage exceeds limit")
    direction = 1 if side.upper() == "BUY" else -1
    return ExecutionEstimate(mid_price + direction * slippage * point, slippage, latency_ms, True)


class LatencyTracker:
    def __init__(self):
        self.samples_ms: list[float] = []

    def measure(self, operation):
        start = perf_counter()
        result = operation()
        self.samples_ms.append((perf_counter() - start) * 1000)
        return result

    @property
    def summary(self) -> dict[str, float]:
        if not self.samples_ms:
            return {"count": 0, "mean_ms": 0.0, "p95_ms": 0.0}
        ordered = sorted(self.samples_ms)
        return {"count": len(ordered), "mean_ms": round(sum(ordered) / len(ordered), 2), "p95_ms": round(ordered[min(len(ordered) - 1, int(len(ordered) * .95))], 2)}
