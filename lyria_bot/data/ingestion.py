"""Normalized multimodal market-data contracts.

Adapters deliberately do not scrape or redistribute licensed data. Connect a
licensed feed by implementing these contracts; strategy code stays unchanged.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from math import exp
from typing import Protocol

import pandas as pd


@dataclass(frozen=True)
class OrderBookLevel:
    price: float
    size: float


@dataclass(frozen=True)
class OrderBookSnapshot:
    symbol: str
    bids: tuple[OrderBookLevel, ...]
    asks: tuple[OrderBookLevel, ...]
    captured_at: datetime

    @property
    def imbalance(self) -> float:
        bid_size, ask_size = sum(level.size for level in self.bids), sum(level.size for level in self.asks)
        return (bid_size - ask_size) / (bid_size + ask_size) if bid_size + ask_size else 0.0

    @property
    def spread(self) -> float | None:
        return self.asks[0].price - self.bids[0].price if self.asks and self.bids else None


@dataclass(frozen=True)
class NewsItem:
    identifier: str
    published_at: datetime
    headline: str
    sentiment: float  # -1 to +1
    relevance: float = 1.0

    def decayed_score(self, half_life_hours: float = 6.0, now: datetime | None = None) -> float:
        now = now or datetime.now(timezone.utc)
        age_hours = max(0, (now - self.published_at).total_seconds() / 3600)
        return self.sentiment * self.relevance * exp(-.69314718056 * age_hours / half_life_hours)


class MarketDataSource(Protocol):
    def order_book(self, symbol: str) -> OrderBookSnapshot: ...
    def news(self, symbols: list[str]) -> list[NewsItem]: ...
    def cross_asset_prices(self, symbols: list[str]) -> dict[str, float]: ...


def aggregate_news(items: list[NewsItem], half_life_hours: float = 6.0) -> float:
    return sum(item.decayed_score(half_life_hours) for item in items)


def cross_asset_features(primary_prices: pd.Series, related_prices: dict[str, pd.Series], window: int = 20) -> dict[str, float]:
    """Return aligned return correlations and momentum for cross-asset inputs."""
    primary_returns = primary_prices.pct_change()
    result: dict[str, float] = {}
    for symbol, prices in related_prices.items():
        aligned = pd.concat([primary_returns, prices.pct_change()], axis=1).dropna().tail(window)
        if len(aligned) < 5:
            continue
        result[f"{symbol}_correlation"] = round(float(aligned.iloc[:, 0].corr(aligned.iloc[:, 1])), 4)
        result[f"{symbol}_momentum"] = round(float(prices.pct_change(min(window, len(prices) - 1)).iloc[-1]), 6)
    return result
