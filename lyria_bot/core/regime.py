"""Online market-regime and feature-stability diagnostics.

This deliberately starts with explainable, dependency-light classifiers.  The
same interface can later be backed by an HMM without changing execution code.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from lyria_bot.core.market_features import enrich_features


@dataclass(frozen=True)
class Regime:
    name: str
    confidence: float
    trend_strength: float
    volatility_percentile: float


def risk_multiplier(regime: str) -> float:
    """Conservative exposure scaling; unknown/high-volatility regimes de-risk."""
    return {"trending": 1.0, "mean_reverting": .7, "low_volatility": .85,
            "high_volatility": .5, "unknown": .4}.get(regime, .4)


def classify_regime(frame: pd.DataFrame, lookback: int = 100) -> Regime:
    features = enrich_features(frame)
    subset = features.tail(min(lookback, len(features))).dropna(subset=["atr_pct", "return_1"])
    if len(subset) < 30:
        return Regime("unknown", 0.0, 0.0, 0.5)
    trend = abs(float(subset.trend_score.tail(20).mean())) / 2
    volatility = float((subset.atr_pct <= subset.atr_pct.iloc[-1]).mean())
    autocorrelation = float(subset.return_1.tail(30).autocorr(lag=1) or 0)
    if volatility >= .8:
        name = "high_volatility"
    elif trend >= .6 and autocorrelation >= -.1:
        name = "trending"
    elif trend <= .25 or autocorrelation < -.15:
        name = "mean_reverting"
    else:
        name = "low_volatility"
    confidence = min(.95, .4 + abs(volatility - .5) + trend * .35)
    return Regime(name, round(confidence, 2), round(trend, 3), round(volatility, 3))


def population_stability_index(reference: pd.Series, current: pd.Series, bins: int = 10) -> float:
    """Measure distribution drift; >0.25 commonly warrants feature review."""
    reference, current = reference.dropna(), current.dropna()
    if len(reference) < bins or len(current) < bins:
        return 0.0
    edges = np.unique(np.quantile(reference, np.linspace(0, 1, bins + 1)))
    if len(edges) < 3:
        return 0.0
    expected = np.histogram(reference, bins=edges)[0] / len(reference)
    actual = np.histogram(current, bins=edges)[0] / len(current)
    expected, actual = np.clip(expected, 1e-6, None), np.clip(actual, 1e-6, None)
    return float(np.sum((actual - expected) * np.log(actual / expected)))


def stability_report(reference: pd.DataFrame, current: pd.DataFrame, columns: list[str], threshold: float = .25) -> dict[str, dict[str, float | bool]]:
    return {column: {"psi": round(score := population_stability_index(reference[column], current[column]), 4), "stable": score < threshold} for column in columns if column in reference and column in current}
