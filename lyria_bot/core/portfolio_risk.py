"""Portfolio-aware sizing and risk estimates, in account-currency fractions."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class PortfolioRisk:
    var_95: float
    expected_shortfall_95: float
    concentration: float
    gross_exposure: float


def fractional_kelly(win_rate: float, win_loss_ratio: float, fraction: float = .25, cap: float = .02) -> float:
    """Conservative Kelly fraction, capped by design for non-stationary markets."""
    if not 0 < win_rate < 1 or win_loss_ratio <= 0:
        return 0.0
    raw = win_rate - (1 - win_rate) / win_loss_ratio
    return round(max(0.0, min(cap, raw * fraction)), 6)


def volatility_target_size(base_risk_pct: float, realized_volatility: float, target_volatility: float, max_risk_pct: float = .02) -> float:
    if realized_volatility <= 0 or target_volatility <= 0:
        return 0.0
    return max(0.0, min(max_risk_pct, base_risk_pct * target_volatility / realized_volatility))


def portfolio_risk(returns: pd.DataFrame, weights: pd.Series) -> PortfolioRisk:
    """Historical VaR/ES with the observed correlation structure preserved."""
    aligned = returns.reindex(columns=weights.index).dropna()
    if aligned.empty:
        return PortfolioRisk(0, 0, 0, float(weights.abs().sum()))
    pnl = aligned.mul(weights, axis=1).sum(axis=1)
    var = max(0.0, -float(pnl.quantile(.05)))
    tail = pnl[pnl <= pnl.quantile(.05)]
    es = max(0.0, -float(tail.mean())) if not tail.empty else var
    normalized = weights.abs() / weights.abs().sum() if weights.abs().sum() else weights
    return PortfolioRisk(round(var, 6), round(es, 6), round(float(normalized.max()), 4), round(float(weights.abs().sum()), 4))
