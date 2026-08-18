"""Model-agnostic ensemble voting and calibrated uncertainty estimates."""
from __future__ import annotations

from dataclasses import dataclass
from math import sqrt
from typing import Iterable


@dataclass(frozen=True)
class ModelSignal:
    model_id: str
    verdict: str
    confidence: float
    weight: float = 1.0


@dataclass(frozen=True)
class EnsembleDecision:
    verdict: str
    confidence: float
    uncertainty: float
    agreement: float
    contributors: tuple[str, ...]


def combine(signals: Iterable[ModelSignal], min_agreement: float = .6) -> EnsembleDecision:
    """Weighted vote. Disagreement raises uncertainty and returns HOLD."""
    signals = tuple(item for item in signals if item.verdict in {"BUY", "SELL", "HOLD"} and 0 <= item.confidence <= 1 and item.weight > 0)
    if not signals:
        return EnsembleDecision("HOLD", 0.0, 1.0, 0.0, ())
    scores = {verdict: 0.0 for verdict in ("BUY", "SELL", "HOLD")}
    total = sum(item.weight for item in signals)
    for item in signals:
        # Agreement is a directional vote; confidence is assessed separately.
        scores[item.verdict] += item.weight
    verdict, best = max(scores.items(), key=lambda pair: pair[1])
    agreement = best / total
    confidences = [item.confidence for item in signals if item.verdict == verdict]
    disagreement = sqrt(sum((value - sum(confidences) / len(confidences)) ** 2 for value in confidences) / len(confidences)) if confidences else 1.0
    uncertainty = min(1.0, (1 - agreement) + disagreement)
    confidence = (sum(confidences) / len(confidences)) * agreement * (1 - disagreement * .5) if confidences else 0.0
    return EnsembleDecision(verdict if agreement >= min_agreement else "HOLD", round(max(0.0, confidence), 3), round(uncertainty, 3), round(agreement, 3), tuple(item.model_id for item in signals))


def reweight_for_regime(signals: Iterable[ModelSignal], regime: str) -> tuple[ModelSignal, ...]:
    """Apply transparent regime-specific trust weights before aggregation."""
    multipliers = {
        "trending": {"technical": 1.25, "market_structure": 1.2, "news": .85},
        "mean_reverting": {"technical": .75, "market_structure": .9, "news": 1.0},
        "high_volatility": {"technical": .65, "market_structure": .8, "news": 1.1},
    }.get(regime, {})
    return tuple(ModelSignal(signal.model_id, signal.verdict, signal.confidence, signal.weight * multipliers.get(signal.model_id, 1.0)) for signal in signals)


def beta_interval(wins: int, losses: int, z_score: float = 1.96) -> tuple[float, float]:
    """Approximate credible interval for a strategy win probability."""
    alpha, beta = wins + 1, losses + 1
    mean = alpha / (alpha + beta)
    variance = (alpha * beta) / ((alpha + beta) ** 2 * (alpha + beta + 1))
    delta = z_score * sqrt(variance)
    return round(max(0.0, mean - delta), 3), round(min(1.0, mean + delta), 3)
