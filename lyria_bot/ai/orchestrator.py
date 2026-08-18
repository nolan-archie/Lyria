"""Evidence-first AI orchestration with deterministic fallback and vision support."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import pandas as pd

from lyria_bot.ai.models import market_structure as market_structure_analysis
from lyria_bot.ai.models import news_sentiment as news_sentiment_analysis
from lyria_bot.ai.models import tech_reasoning as tech_analysis
from lyria_bot.ai.models import verdict as verdict_generator
from lyria_bot.ai.providers import AIClient, AIMessage, AIProviderError, parse_json_object
from lyria_bot.core.market_features import feature_snapshot, validate_ohlc


VALID_VERDICTS = frozenset({"BUY", "SELL", "HOLD"})


@dataclass(frozen=True)
class AnalysisResult:
    verdict: str
    confidence: float
    reasoning: str
    evidence: dict[str, Any]
    provider: str | None = None


def call_openrouter_api(prompt: str, model_index: int = 0, retries: int = 3, backoff_factor: float = 2) -> str:
    """Legacy compatibility wrapper; provider now comes from environment."""
    del model_index, retries, backoff_factor
    try:
        return AIClient().complete([AIMessage("user", prompt)]).text
    except AIProviderError as exc:
        logging.warning("LLM unavailable: %s", exc)
        return f"Error: {exc}"


def _rule_confidence(verdict: str, evidence: dict[str, Any]) -> float:
    technical = evidence["technical"]
    strength = abs(float(technical.get("trend", {}).get("strength", 0)))
    patterns = len(technical.get("patterns", []))
    structures = len(evidence["market_structure"].get("fair_value_gaps", [])) + len(evidence["market_structure"].get("order_blocks", []))
    base = 0.50 + min(0.20, strength * 0.10) + min(0.15, patterns * 0.05) + min(0.15, structures * 0.025)
    return round(base if verdict != "HOLD" else min(base, 0.55), 2)


def analyze(ohlc_df: pd.DataFrame, symbol: str, *, chart_urls: tuple[str, ...] = (), client: AIClient | None = None) -> AnalysisResult:
    """Return a validated decision. LLMs may refine, never bypass, safeguards."""
    clean = validate_ohlc(ohlc_df)
    evidence = {
        "symbol": symbol,
        "features": feature_snapshot(clean),
        "market_structure": market_structure_analysis.get_market_structure_analysis(clean, symbol),
        "technical": tech_analysis.get_technical_analysis(clean, symbol),
        "news": news_sentiment_analysis.get_news_sentiment(symbol),
    }
    rule_verdict, rule_reasoning = verdict_generator.generate_verdict(evidence["market_structure"], evidence["technical"], evidence["news"])
    confidence = _rule_confidence(rule_verdict, evidence)
    reasoning = "; ".join(rule_reasoning) or "No high-quality deterministic confluence."
    if rule_verdict == "HOLD":
        return AnalysisResult("HOLD", confidence, reasoning, evidence)

    prompt = (
        "You are a trading-analysis reviewer. Return JSON only with verdict (BUY, SELL, or HOLD), "
        "confidence (0 to 1), and reasoning (under 80 words). Do not invent market data. "
        "The deterministic system proposes a trade; reject it if evidence is contradictory.\n"
        f"Deterministic verdict: {rule_verdict}; confidence: {confidence}.\nEvidence: {evidence}"
    )
    try:
        response = (client or AIClient()).complete([AIMessage("user", prompt, chart_urls)], json_mode=True)
        output = parse_json_object(response.text)
        verdict = str(output.get("verdict", "HOLD")).upper()
        model_confidence = float(output.get("confidence", 0))
        if verdict not in VALID_VERDICTS or not 0 <= model_confidence <= 1:
            raise ValueError("Invalid verdict schema")
        # A model may veto an entry, but cannot flip direction without a human-reviewed strategy.
        final_verdict = rule_verdict if verdict == rule_verdict else "HOLD"
        final_confidence = min(confidence, model_confidence) if final_verdict != "HOLD" else min(confidence, 0.55)
        return AnalysisResult(final_verdict, round(final_confidence, 2), str(output.get("reasoning", reasoning))[:1000], evidence, response.provider)
    except (AIProviderError, ValueError, TypeError) as exc:
        logging.info("Using deterministic analysis for %s: %s", symbol, exc)
        return AnalysisResult(rule_verdict, confidence, reasoning, evidence)


def get_ai_analysis(ohlc_df: pd.DataFrame, symbol: str) -> tuple[str, str]:
    """Compatibility API consumed by the existing trade manager."""
    result = analyze(ohlc_df, symbol)
    return result.verdict, result.reasoning
