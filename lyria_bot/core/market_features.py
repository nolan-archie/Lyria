"""Deterministic, dependency-light market feature engineering."""
from __future__ import annotations

import numpy as np
import pandas as pd


REQUIRED_COLUMNS = {"open", "high", "low", "close"}


def validate_ohlc(frame: pd.DataFrame, minimum_rows: int = 60) -> pd.DataFrame:
    """Return clean OHLCV data or raise a useful error before a trade cycle."""
    missing = REQUIRED_COLUMNS - set(frame.columns)
    if missing:
        raise ValueError(f"OHLC data is missing columns: {', '.join(sorted(missing))}")
    clean = frame.copy().sort_index().dropna(subset=list(REQUIRED_COLUMNS))
    if len(clean) < minimum_rows:
        raise ValueError(f"Need at least {minimum_rows} clean candles; received {len(clean)}.")
    if (clean["high"] < clean[["open", "close", "low"]].max(axis=1)).any() or (clean["low"] > clean[["open", "close", "high"]].min(axis=1)).any():
        raise ValueError("OHLC data contains impossible high/low values.")
    return clean


def enrich_features(frame: pd.DataFrame) -> pd.DataFrame:
    """Add trend, momentum, volatility, volume, and candle-quality features."""
    df = validate_ohlc(frame)
    close, high, low = df["close"], df["high"], df["low"]
    result = df.copy()
    result["return_1"] = close.pct_change()
    result["return_5"] = close.pct_change(5)
    result["ema_9"] = close.ewm(span=9, adjust=False).mean()
    result["ema_21"] = close.ewm(span=21, adjust=False).mean()
    result["sma_50"] = close.rolling(50).mean()
    result["trend_score"] = np.sign(result["ema_9"] - result["ema_21"]) + np.sign(result["ema_21"] - result["sma_50"])
    delta = close.diff()
    gain, loss = delta.clip(lower=0), -delta.clip(upper=0)
    rs = gain.ewm(alpha=1 / 14, adjust=False).mean() / loss.ewm(alpha=1 / 14, adjust=False).mean().replace(0, np.nan)
    result["rsi_14"] = 100 - (100 / (1 + rs))
    tr = pd.concat([high - low, (high - close.shift()).abs(), (low - close.shift()).abs()], axis=1).max(axis=1)
    result["atr_14"] = tr.ewm(alpha=1 / 14, adjust=False).mean()
    result["atr_pct"] = result["atr_14"] / close
    result["bb_mid"] = close.rolling(20).mean()
    std = close.rolling(20).std(ddof=0)
    result["bb_upper"], result["bb_lower"] = result["bb_mid"] + 2 * std, result["bb_mid"] - 2 * std
    result["bb_position"] = (close - result["bb_lower"]) / (result["bb_upper"] - result["bb_lower"]).replace(0, np.nan)
    result["range"] = high - low
    result["body_ratio"] = (close - df["open"]).abs() / result["range"].replace(0, np.nan)
    result["volume_ratio"] = (df.get("tick_volume", pd.Series(1.0, index=df.index)) / df.get("tick_volume", pd.Series(1.0, index=df.index)).rolling(20).mean())
    return result.replace([np.inf, -np.inf], np.nan)


def feature_snapshot(frame: pd.DataFrame) -> dict[str, float | str]:
    enriched = enrich_features(frame)
    last = enriched.iloc[-1]
    return {
        "close": float(last.close), "ema_9": float(last.ema_9), "ema_21": float(last.ema_21),
        "rsi_14": round(float(last.rsi_14), 2), "atr_14": float(last.atr_14), "atr_pct": float(last.atr_pct),
        "bb_position": round(float(last.bb_position), 3), "trend_score": int(last.trend_score),
        "volume_ratio": round(float(last.volume_ratio), 2),
        "regime": "high_volatility" if last.atr_pct > enriched.atr_pct.tail(50).median() * 1.5 else "normal",
    }
