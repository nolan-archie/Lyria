### FILE: lyria_bot/ai/models/market_structure.py ###
import pandas as pd
import numpy as np


def get_market_structure_analysis(ohlc_df: pd.DataFrame, symbol: str) -> dict:
    """A simplified model for identifying market structure elements like
    Fair Value Gaps (FVG), Order Blocks (OB), and Liquidity (equal Highs/Lows).

    Analyzes OHLC data to find simplified market structure elements.

    Args:
        ohlc_df (pd.DataFrame): DataFrame with columns ['open', 'high', 'low', 'close'].
        symbol (str): The trading symbol being analyzed.

    Returns:
        dict: A dictionary containing lists of identified market structures.
    """
    analysis = {
        "fair_value_gaps": [],
        "order_blocks": [],
        "liquidity_zones": []
    }

    if len(ohlc_df) < 5:
        return analysis

    # 1. Fair Value Gap (FVG) Detection
    # A simple FVG is a 3-candle pattern where there's a gap between the
    # high of the 1st candle and the low of the 3rd candle (or vice-versa).
    for i in range(2, len(ohlc_df)):
        prev_high = ohlc_df['high'].iloc[i - 2]
        prev_low = ohlc_df['low'].iloc[i - 2]
        next_low = ohlc_df['low'].iloc[i]
        next_high = ohlc_df['high'].iloc[i]

        # Bullish FVG
        if ohlc_df['close'].iloc[i - 1] > ohlc_df['open'].iloc[i - 1] and next_low > prev_high:
            analysis["fair_value_gaps"].append({
                "type": "bullish",
                "price_range": (prev_high, next_low),
                "time": ohlc_df.index[i]
            })

        # Bearish FVG
        if ohlc_df['close'].iloc[i - 1] < ohlc_df['open'].iloc[i - 1] and next_high < prev_low:
            analysis["fair_value_gaps"].append({
                "type": "bearish",
                "price_range": (next_high, prev_low),
                "time": ohlc_df.index[i]
            })

    # 2. Order Block (OB) Detection
    # Over-simplified: Last down-candle before a strong up-move, or vice-versa.
    for i in range(1, len(ohlc_df) - 1):
        is_down_candle = ohlc_df['close'].iloc[i] < ohlc_df['open'].iloc[i]
        is_strong_up_move = ohlc_df['close'].iloc[i + 1] > ohlc_df['open'].iloc[i + 1] and \
            (ohlc_df['close'].iloc[i + 1] - ohlc_df['open'].iloc[i + 1]) > \
            (ohlc_df['high'].iloc[i] - ohlc_df['low'].iloc[i]) * 1.5

        if is_down_candle and is_strong_up_move:
            analysis["order_blocks"].append({
                "type": "bullish",
                "price_range": (ohlc_df['low'].iloc[i], ohlc_df['high'].iloc[i]),
                "time": ohlc_df.index[i]
            })

        is_up_candle = ohlc_df['close'].iloc[i] > ohlc_df['open'].iloc[i]
        is_strong_down_move = ohlc_df['close'].iloc[i + 1] < ohlc_df['open'].iloc[i + 1] and \
            (ohlc_df['open'].iloc[i + 1] - ohlc_df['close'].iloc[i + 1]) > \
            (ohlc_df['high'].iloc[i] - ohlc_df['low'].iloc[i]) * 1.5

        if is_up_candle and is_strong_down_move:
            analysis["order_blocks"].append({
                "type": "bearish",
                "price_range": (ohlc_df['low'].iloc[i], ohlc_df['high'].iloc[i]),
                "time": ohlc_df.index[i]
            })

    # 3. Liquidity Zone (Equal Highs/Lows) Detection
    # Look back over the last 20 candles for similar price levels.
    window = 20
    tolerance = 0.0005  # Price tolerance for equality (adjust for symbol)

    for i in range(window, len(ohlc_df)):
        recent_highs = ohlc_df["high"].iloc[i - window:i]
        recent_lows = ohlc_df["low"].iloc[i - window:i]
        current_high = ohlc_df["high"].iloc[i]
        current_low = ohlc_df["low"].iloc[i]

        # Equal Highs (Buy-side liquidity)
        similar_highs = recent_highs[abs(recent_highs - current_high) < tolerance]
        if len(similar_highs) > 0:
            analysis["liquidity_zones"].append({
                "type": "equal_highs",
                "price_level": current_high,
                "count": len(similar_highs) + 1
            })

        # Equal Lows (Sell-side liquidity)
        similar_lows = recent_lows[abs(recent_lows - current_low) < tolerance]
        if len(similar_lows) > 0:
            analysis["liquidity_zones"].append({
                "type": "equal_lows",
                "price_level": current_low,
                "count": len(similar_lows) + 1
            })

    return analysis
