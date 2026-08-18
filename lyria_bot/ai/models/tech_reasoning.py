### FILE: lyria_bot/ai/models/tech_reasoning.py ###
import pandas as pd
import numpy as np


def get_technical_analysis(ohlc_df: pd.DataFrame, symbol: str) -> dict:
    """Performs basic technical analysis to identify trend and patterns.

    Args:
        ohlc_df (pd.DataFrame): DataFrame with OHLC data.
        symbol (str): The trading symbol.

    Returns:
        dict: A dictionary containing technical analysis findings.
    """
    analysis = {
        "trend": {"direction": "Sideways", "strength": 0},
        "patterns": [],
        "key_levels": {}
    }

    if len(ohlc_df) < 20:
        return analysis

    # 1. Trend Analysis using a simple moving average slope
    short_ma = ohlc_df['close'].rolling(window=10).mean()
    long_ma = ohlc_df['close'].rolling(window=50).mean()

    # Use the slope of the long MA for trend direction
    y = long_ma.dropna().values
    x = np.arange(len(y))
    slope, _ = np.polyfit(x, y, 1)

    if slope > 0.0001:  # Threshold to avoid noise
        analysis["trend"]["direction"] = "Uptrend"
        analysis["trend"]["strength"] = 1
    elif slope < -0.0001:
        analysis["trend"]["direction"] = "Downtrend"
        analysis["trend"]["strength"] = -1
    else:
        analysis["trend"]["direction"] = "Sideways"
        analysis["trend"]["strength"] = 0

    # Add MA crossover sigma
    if short_ma.iloc[-1] > long_ma.iloc[-1] and short_ma.iloc[-2] < long_ma.iloc[-2]:
        analysis["patterns"].append("Bullish MA Crossover")
    elif short_ma.iloc[-1] < long_ma.iloc[-1] and short_ma.iloc[-2] > long_ma.iloc[-2]:
        analysis["patterns"].append("Bearish MA Crossover")

    # 2. Key Level Detection (Recent High/Low)
    analysis["key_levels"]["recent_high"] = ohlc_df['high'].tail(20).max()
    analysis["key_levels"]["recent_low"] = ohlc_df['low'].tail(20).min()

    # 3. Simple candlestick pattern detection: Bullish/Bearish Engulfing
    last_candle = ohlc_df.iloc[-1]
    prev_candle = ohlc_df.iloc[-2]

    is_bullish_engulfing = (
        last_candle['close'] > last_candle['open'] and
        prev_candle['close'] < prev_candle['open'] and
        last_candle['close'] > prev_candle['open'] and
        last_candle['open'] < prev_candle['close']
    )
    if is_bullish_engulfing:
        analysis["patterns"].append("Bullish Engulfing")

    is_bearish_engulfing = (
        last_candle['close'] < last_candle['open'] and
        prev_candle['close'] > prev_candle['open'] and
        last_candle['open'] > prev_candle['close'] and
        last_candle['close'] < prev_candle['open']
    )
    if is_bearish_engulfing:
        analysis["patterns"].append("Bearish Engulfing")

    return analysis
