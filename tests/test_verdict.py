### FILE: lyria_bot/tests/test_verdict.py ###
import pytest

from lyria_bot.ai.models.verdict import generate_verdict


@pytest.fixture
def neutral_inputs():
    """Provides a set of neutral analysis dictionaries."""
    return {
        "market_structure": {"fair_value_gaps": [], "order_blocks": [], "liquidity_zones": []},
        "tech_analysis": {"trend": {"direction": "Sideways", "strength": 0}, "patterns": [], "key_levels": {}},
        "news_sentiment": {"sentiment_label": "Neutral", "final_score": 0, "headline": "Market awaits data."}
    }


@pytest.fixture
def bullish_inputs():
    """Provides a set of strongly bullish analysis dictionaries."""
    return {
        "market_structure": {
            "fair_value_gaps": [{"type": "bullish"}],
            "order_blocks": [{"type": "bullish"}],
            "liquidity_zones": []
        },
        "tech_analysis": {
            "trend": {"direction": "Uptrend", "strength": 1},
            "patterns": ["Bullish MA Crossover", "Bullish Engulfing"],
            "key_levels": {}
        },
        "news_sentiment": {"sentiment_label": "Positive", "final_score": 1, "headline": "Strong jobs report."}
    }


@pytest.fixture
def bearish_inputs():
    """Provides a set of strongly bearish analysis dictionaries."""
    return {
        "market_structure": {
            "fair_value_gaps": [{"type": "bearish"}],
            "order_blocks": [{"type": "bearish"}],
            "liquidity_zones": []
        },
        "tech_analysis": {
            "trend": {"direction": "Downtrend", "strength": -1},
            "patterns": ["Bearish MA Crossover", "Bearish Engulfing"],
            "key_levels": {}
        },
        "news_sentiment": {"sentiment_label": "Negative", "final_score": -1, "headline": "Inflation hits high."}
    }


def test_hold_verdict_on_neutral_data(neutral_inputs):
    """Tests that neutral data results in a HOLD verdict."""
    verdict, reasoning = generate_verdict(**neutral_inputs)
    assert verdict == "HOLD"


def test_buy_verdict_on_strong_bullish_data(bullish_inputs):
    """Tests that strong bullish signals result in a BUY verdict."""
    verdict, reasoning = generate_verdict(**bullish_inputs)
    assert verdict == "BUY"
    assert "bullish order block" in " ".join(reasoning)


def test_sell_verdict_on_strong_bearish_data(bearish_inputs):
    """Tests that strong bearish signals result in a SELL verdict."""
    verdict, reasoning = generate_verdict(**bearish_inputs)
    assert verdict == "SELL"
    assert "bearish order block" in " ".join(reasoning)


def test_conflicting_data_results_in_hold(neutral_inputs):
    """Tests that conflicting signals (bullish tech, bearish news) result in
    HOLD.
    """
    conflicting_inputs = neutral_inputs
    # Strong bullish technicals
    conflicting_inputs["tech_analysis"]["trend"] = {"direction": "Uptrend", "strength": 1}
    conflicting_inputs["tech_analysis"]["patterns"].append("Bullish Engulfing")
    # Strong bearish news
    conflicting_inputs["news_sentiment"]["sentiment_label"] = "Negative"
    conflicting_inputs["news_sentiment"]["final_score"] = -2

    verdict, reasoning = generate_verdict(**conflicting_inputs)
    assert verdict == "HOLD"
