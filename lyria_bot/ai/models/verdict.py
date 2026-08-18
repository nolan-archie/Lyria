### FILE: lyria_bot/ai/models/verdict.py ###
import logging

from lyria_bot.ai.models import market_structure as ms_model
from lyria_bot.ai.models import tech_reasoning as tech_model


def generate_verdict(market_structure: dict, tech_analysis: dict, news_sentiment: dict) -> tuple:
    """Aggregates analysis from other models to produce a final trade
    verdict.

    Args:
        market_structure (dict): Analysis from market_structure.py.
        tech_analysis (dict): Analysis from tech_reasoning.py.
        news_sentiment (dict): Analysis from news_sentiment.py.

    Returns:
        tuple: (verdict, reasoning) where verdict is 'BUY', 'SELL', or 'HOLD'.
    """
    buy_score = 0
    sell_score = 0
    reasoning = []

    # --- Technical Score (70% weight) ---
    # weights are 70% for technicals and 30% for news_sentiment
    technical_score = 0

    if tech_analysis.get("trend", {}).get("direction") == "Uptrend":
        technical_score += 1
    elif tech_analysis.get("trend", {}).get("direction") == "Downtrend":
        technical_score -= 1

    if "Bullish MA Crossover" in tech_analysis.get("patterns", []):
        technical_score += 1.5
        reasoning.append("Bullish MA Crossover detected.")
    elif "Bearish MA Crossover" in tech_analysis.get("patterns", []):
        technical_score -= 1.5
        reasoning.append("Bearish MA Crossover detected.")

    if "Bullish Engulfing" in tech_analysis.get("patterns", []):
        technical_score += 1
        reasoning.append("Bullish Engulfing candle formed.")
    elif "Bearish Engulfing" in tech_analysis.get("patterns", []):
        technical_score -= 1
        reasoning.append("Bearish Engulfing candle formed.")

    # Market Structure Analysis
    if any(f["type"] == "bullish" for f in market_structure.get("fair_value_gaps", [])):
        technical_score += 1
        reasoning.append("Bullish FVG detected, suggesting upward potential.")
    if any(f["type"] == "bearish" for f in market_structure.get("fair_value_gaps", [])):
        technical_score -= 1
        reasoning.append("Bearish FVG detected, suggesting downward potential.")

    if any(ob["type"] == "bullish" for ob in market_structure.get("order_blocks", [])):
        technical_score += 1
        reasoning.append("Price is reacting from a bullish order block.")
    if any(ob["type"] == "bearish" for ob in market_structure.get("order_blocks", [])):
        technical_score -= 1
        reasoning.append("Price is reacting from a bearish order block.")

    if any(lz["type"] == "equal_lows" for lz in market_structure.get("liquidity_zones", [])):
        reasoning.append("Equal lows present below, could be a target for a down move.")
    if any(lz["type"] == "equal_highs" for lz in market_structure.get("liquidity_zones", [])):
        reasoning.append("Equal highs present above, could be a target for an up move.")

    # --- News Score (30% weight) ---
    news_score = news_sentiment.get("final_score", 0)
    reasoning.append(f"News sentiment: {news_sentiment.get('sentiment_label', 'N/A')}")

    # --- Final Weighted Score ---
    # normalize scores to a common scale
    is_fine = True
    # max possible tech score is ~8, max possible news is +/- 3
    final_score = (technical_score * 0.7) + (news_score * 0.3)

    weighted = f"Verdict scoring: technical={technical_score:.2f}, news={news_score:.2f}, final={final_score:.2f}"
    logging.info(weighted)

    if final_score > 1.5:
        verdict = "BUY"
    elif final_score < -1.5:
        verdict = "SELL"
    else:
        verdict = "HOLD"

    return verdict, reasoning
