"""Pre-trade guardrails. These are deterministic and cannot be overridden by an LLM."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path


@dataclass(frozen=True)
class GuardrailDecision:
    allowed: bool
    reasons: tuple[str, ...]


@dataclass
class RiskLimits:
    max_open_positions: int = 3
    max_positions_per_symbol: int = 1
    max_daily_loss_pct: float = 3.0
    max_spread_points: float = 30.0
    min_confidence: float = 0.65
    cooldown_minutes: int = 15
    max_consecutive_losses: int = 4
    max_portfolio_var: float = .02
    external_kill_file: str = "lyria_kill_switch.json"
    kill_switch: bool = False


class TradeGuard:
    def __init__(self, limits: RiskLimits | None = None):
        self.limits = limits or RiskLimits()
        self._last_trade_at: dict[str, datetime] = {}
        self._consecutive_losses = 0

    def evaluate(self, *, symbol: str, confidence: float, open_positions: list[dict], daily_pnl: float, balance: float, spread_points: float | None = None, portfolio_var: float | None = None) -> GuardrailDecision:
        reasons: list[str] = []
        now = datetime.now(timezone.utc)
        if self.limits.kill_switch:
            reasons.append("kill switch is enabled")
        if self.limits.external_kill_file and Path(self.limits.external_kill_file).exists():
            reasons.append("external watchdog kill switch is tripped")
        if confidence < self.limits.min_confidence:
            reasons.append(f"confidence {confidence:.2f} is below the minimum")
        if len(open_positions) >= self.limits.max_open_positions:
            reasons.append("maximum open-position limit reached")
        if sum(position.get("symbol") == symbol for position in open_positions) >= self.limits.max_positions_per_symbol:
            reasons.append(f"position already open for {symbol}")
        if balance > 0 and daily_pnl <= -(balance * self.limits.max_daily_loss_pct / 100):
            reasons.append("daily loss limit reached")
        if spread_points is not None and spread_points > self.limits.max_spread_points:
            reasons.append(f"spread {spread_points:.1f} exceeds limit")
        if self._consecutive_losses >= self.limits.max_consecutive_losses:
            reasons.append("maximum consecutive-loss limit reached")
        if portfolio_var is not None and portfolio_var > self.limits.max_portfolio_var:
            reasons.append("portfolio VaR limit reached")
        last = self._last_trade_at.get(symbol)
        if last and now - last < timedelta(minutes=self.limits.cooldown_minutes):
            reasons.append(f"{symbol} is in cooldown")
        return GuardrailDecision(not reasons, tuple(reasons))

    def record_trade(self, symbol: str) -> None:
        self._last_trade_at[symbol] = datetime.now(timezone.utc)

    def record_closed_trade(self, pnl: float) -> None:
        self._consecutive_losses = self._consecutive_losses + 1 if pnl < 0 else 0
