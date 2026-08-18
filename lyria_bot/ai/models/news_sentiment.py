### FILE: lyria_bot/ai/models/news_sentiment.py ###
import random

from lyria_bot.data.ingestion import NewsItem, aggregate_news


def get_news_sentiment(symbol: str, news_items: list[NewsItem] | None = None, half_life_hours: float = 6.0) -> dict:
    """Simulates fetching and analyzing news sentiment for a given currency pair.
    In a real application, this would call a real news API.

    Args:
        symbol (str): The trading symbol (e.g., 'EURUSD').

    Returns:
        dict: A dictionary with sentiment score for the base and quote currency.
    """
    base_currency, quote_currency = symbol[:3], symbol[3:]

    # Production callers supply timestamped feed items. Their contribution
    # decays continuously so a stale headline cannot dominate a fresh signal.
    if news_items is not None:
        final_score = aggregate_news(news_items, half_life_hours)
        label = "Positive" if final_score > .1 else "Negative" if final_score < -.1 else "Neutral"
        headline = news_items[0].headline if news_items else "No relevant fresh news."
        return {"sentiment_label": label, "final_score": round(final_score, 4), "headline": headline, "key_headline": headline,
                "source_count": len(news_items), "half_life_hours": half_life_hours}

    # Compatibility fallback for installations without a licensed news feed.
    mock_events = {
        "USD": [
            {"event": "Non-Farm Payroll", "impact": "high", "sentiment": "positive"},
            {"event": "CPI Inflation Decision", "impact": "high", "sentiment": "negative"},
            {"event": "Fed Interest Rate Decision", "impact": "high", "sentiment": "medium"},
        ],
        "EUR": [
            {"event": "ECB Press Conference", "impact": "high", "sentiment": "positive"},
            {"event": "German Industrial Production", "impact": "medium", "sentiment": "neutral"},
        ],
        "GBP": [
            {"event": "BOE Inflation Report", "impact": "high", "sentiment": "negative"},
        ],
        "JPY": [
            {"event": "BOJ Outlook Report", "impact": "high", "sentiment": "neutral"},
        ],
    }

    # Mock news headlines
    mock_headlines = {
        "positive": [
            "Stronger than expected job growth boosts economic outlook.",
            "Central bank maintains hawkish stance amid inflation fears.",
            "Retail sales surge, indicating robust consumer confidence.",
        ],
        "negative": [
            "Unexpected drop in manufacturing PMI signals slowdown.",
            "Geopolitical tensions rise, investors flock to safe havens.",
            "Inflation hits decade high, eroding purchasing power.",
        ],
        "neutral": [
            "Market awaits key inflation data for directional cues.",
            "Central bank maintains steady policy, adopts wait-and-see approach.",
            "GDP growth meets expectations, no surprises for the market.",
        ],
    }

    # Overall sentiment for the pair: if base score is positive and quote score
    # is negative, it's bullish
    base_event = random.choice(mock_events.get(base_currency, [{"sentiment": "neutral"}]))
    quote_event = random.choice(mock_events.get(quote_currency, [{"sentiment": "neutral"}]))

    sentiments = {"positive": 1, "neutral": 0, "negative": -1}
    base_score = sentiments.get(base_event["sentiment"], 0)
    quote_score = sentiments.get(quote_event["sentiment"], 0)

    final_score = base_score - quote_score

    if final_score > 0:
        sentiment_label = "Positive"
        headline = random.choice(mock_headlines["positive"])
    elif final_score < 0:
        sentiment_label = "Negative"
        headline = random.choice(mock_headlines["negative"])
    else:
        sentiment_label = "Neutral"
        headline = random.choice(mock_headlines["neutral"])

    return {
        "sentiment_label": sentiment_label,
        "final_score": final_score,
        "headline": headline,
        "key_headline": headline
    }
