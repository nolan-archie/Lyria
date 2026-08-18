from types import SimpleNamespace

import pandas as pd
import pytest

from lyria_bot.ai.providers import AIClient, AIMessage, ProviderSettings
from lyria_bot.core.market_features import enrich_features, validate_ohlc
from lyria_bot.core.risk_engine import InstrumentSpec, RiskEngine
from lyria_bot.core.safety import RiskLimits, TradeGuard


def candles(rows=70):
    index = pd.date_range("2025-01-01", periods=rows, freq="h")
    close = pd.Series(range(rows), index=index, dtype=float) / 10 + 1.1
    return pd.DataFrame({"open": close - .01, "high": close + .02, "low": close - .02, "close": close, "tick_volume": 100}, index=index)


def test_features_validate_and_enrich_ohlc():
    frame = enrich_features(candles())
    assert {"rsi_14", "atr_14", "bb_position", "trend_score"}.issubset(frame.columns)
    with pytest.raises(ValueError, match="at least"):
        validate_ohlc(candles(10))


def test_guard_blocks_kill_switch_and_daily_loss():
    guard = TradeGuard(RiskLimits(kill_switch=True, max_daily_loss_pct=1))
    result = guard.evaluate(symbol="EURUSD", confidence=.9, open_positions=[], daily_pnl=-101, balance=10_000, spread_points=1)
    assert not result.allowed
    assert "kill switch is enabled" in result.reasons
    assert "daily loss limit reached" in result.reasons


def test_broker_aware_position_size_rounds_down():
    engine = RiskEngine({"balance": 10_000}, risk_percent=1, rr_ratio=2)
    spec = InstrumentSpec(tick_size=.00001, tick_value=1, volume_min=.01, volume_max=10, volume_step=.01)
    assert engine.calculate_position_size("EURUSD", 1.1, 1.099, spec) == pytest.approx(1.0)
    assert engine.calculate_position_size("EURUSD", 1.1, 1.099, spec) != 1.01


def test_openai_compatible_client_supports_vision_and_json():
    captured = {}

    class Session:
        def post(self, url, headers, json, timeout):
            captured.update(url=url, headers=headers, json=json, timeout=timeout)
            return SimpleNamespace(raise_for_status=lambda: None, json=lambda: {"choices": [{"message": {"content": '{"verdict":"BUY"}'}}], "usage": {"total_tokens": 1}})

    client = AIClient(ProviderSettings(provider="compatible", model="test", api_key="key", base_url="https://example.test/v1"), Session())
    response = client.complete([AIMessage("user", "read chart", ("https://example.test/chart.png",))], json_mode=True)
    assert response.text == '{"verdict":"BUY"}'
    assert captured["json"]["response_format"] == {"type": "json_object"}
    assert captured["json"]["messages"][0]["content"][1]["type"] == "image_url"
