"""Simple, reproducible walk-forward backtesting for signal functions."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import pandas as pd

from lyria_bot.core.execution import estimate_fill


@dataclass(frozen=True)
class BacktestResult:
    trades: int
    win_rate: float
    total_r: float
    max_drawdown_r: float
    equity_curve: pd.Series


def walk_forward(frame: pd.DataFrame, signal: Callable[[pd.DataFrame], str], *, lookback: int = 60, holding_bars: int = 8, stop_atr: float = 1.0, target_r: float = 2.0, spread_points: float = 0.0, point: float = 1.0, slippage_points: float = 0.0, latency_bars: int = 0, participation: float = 0.0, max_slippage_points: float = 10.0) -> BacktestResult:
    """Evaluate a strategy without look-ahead bias using close-to-close exits.

    ``signal`` receives only candles that would have existed at decision time.
    Results are measured in R, with spread/slippage and delayed entry costs.
    """
    if len(frame) < lookback + holding_bars + 1:
        raise ValueError("Not enough candles for this backtest configuration.")
    from lyria_bot.core.market_features import enrich_features

    df = enrich_features(frame)
    outcomes: list[float] = []
    equity: list[float] = [0.0]
    for end in range(lookback, len(df) - holding_bars):
        history = df.iloc[:end]
        future = df.iloc[end + latency_bars:end + latency_bars + holding_bars]
        if future.empty:
            continue
        direction = signal(history)
        if direction not in {"BUY", "SELL"}:
            continue
        raw_entry, risk = float(future.open.iloc[0]), float(history.atr_14.iloc[-1] * stop_atr)
        if risk <= 0:
            continue
        fill = estimate_fill(side=direction, mid_price=raw_entry, spread_points=spread_points,
                             point=point, volatility_points=slippage_points,
                             participation=participation, max_slippage_points=max_slippage_points)
        if not fill.accepted:
            continue
        entry = fill.fill_price
        target = entry + risk * target_r if direction == "BUY" else entry - risk * target_r
        stop = entry - risk if direction == "BUY" else entry + risk
        outcome = (float(future.close.iloc[-1]) - entry) / risk if direction == "BUY" else (entry - float(future.close.iloc[-1])) / risk
        for candle in future.itertuples():
            if direction == "BUY" and candle.low <= stop:
                outcome = -1.0; break
            if direction == "SELL" and candle.high >= stop:
                outcome = -1.0; break
            if direction == "BUY" and candle.high >= target:
                outcome = target_r; break
            if direction == "SELL" and candle.low <= target:
                outcome = target_r; break
        outcomes.append(outcome)
        equity.append(equity[-1] + outcome)
    curve = pd.Series(equity)
    drawdown = curve - curve.cummax()
    return BacktestResult(len(outcomes), (sum(item > 0 for item in outcomes) / len(outcomes) if outcomes else 0.0), sum(outcomes), float(drawdown.min()), curve)
