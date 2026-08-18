### FILE: lyria_bot/tests/test_trade_manager.py ###
import pytest
from unittest.mock import patch, MagicMock
from types import SimpleNamespace

from lyria_bot.core.trade_manager import TradeManager

# Mock the MetaTrader5 library before it's imported by other modules,
# since this is crucial for tests to run in an environment without MT5
# installed.
mt5_mock = MagicMock()
mt5_mock.TRADE_ACTION_DEAL = 1
mt5_mock.ORDER_TYPE_BUY = 0
mt5_mock.ORDER_TYPE_SELL = 1
mt5_mock.TRADE_RETCODE_DONE = 10009
mt5_mock.TIMEFRAME_H1 = 16408

@pytest.fixture(autouse=True)
def patch_mt5_library(monkeypatch):
    """Patch the already imported adapter, rather than patching a fake module path."""
    import lyria_bot.core.trade_manager as trade_manager_module
    monkeypatch.setattr(trade_manager_module, "mt5", mt5_mock)
    monkeypatch.setattr(trade_manager_module, "MT5_AVAILABLE", True)


@pytest.fixture
def trade_manager_instance(tmp_path):
    """Provides a TradeManager instance with mocked dependencies."""
    # Write a mock config.ini for the test
    config_content = """
[trading]
symbols = EURUSD
risk_per_trade_percent = 1.0
risk_reward_ratio = 2.0
timeframe = H1
candles_to_fetch = 100

[telegram]
enabled = false
"""
    config_path = tmp_path / "config.ini"
    config_path.write_text(config_content)

    tm = TradeManager(config_path=str(config_path))
    return tm


def test_connection_success(trade_manager_instance):
    """Tests a successful connection to MT5."""
    mt5_mock.reset_mock()
    mt5_mock.initialize.return_value = True
    mt5_mock.login.return_value = True

    tm = trade_manager_instance
    result = tm.connect()

    assert result is True
    assert tm.is_connected is True
    mt5_mock.login.assert_called_once()


def test_connection_failure(trade_manager_instance):
    """Tests a failed connection to MT5."""
    mt5_mock.reset_mock()
    mt5_mock.initialize.return_value = False  # Simulate failure

    tm = trade_manager_instance
    result = tm.connect()

    assert result is False
    assert tm.is_connected is False


@patch('lyria_bot.core.trade_manager.classify_regime')
@patch('lyria_bot.core.trade_manager.ai_orchestrator.analyze')
def test_run_trade_cycle_buy_signal(mock_analyze, mock_regime, trade_manager_instance):
    """Tests the trade cycle when a BUY signal is received."""
    tm = trade_manager_instance
    tm.is_connected = True

    # Arrange
    # Mock AI to return a BUY signal
    mock_analyze.return_value = SimpleNamespace(verdict="BUY", reasoning="Strong bullish structure", confidence=.9, provider="test", model="test", prompt_version="test")
    mock_regime.return_value = SimpleNamespace(name="trending", confidence=.9)

    # Mock MT5 data fetching
    mock_ohlc_data = MagicMock()
    mock_ohlc_data.empty = False
    tm.fetch_ohlc_data = MagicMock(return_value=mock_ohlc_data)
    tm.get_open_positions = MagicMock(return_value=[])

    # Mock risk engine calculation
    tm.execute_trade = MagicMock()

    # Act
    tm.run_trade_cycle()

    # Assert
    # Check that analysis was called for each symbol in config
    assert len(mock_analyze.call_args_list) == len(tm.symbols)
    for call in mock_analyze.call_args_list:
        assert call[0][1] in tm.symbols

    # Check that execute_trade was called with a 'BUY' verdict
    tm.execute_trade.assert_any_call('EURUSD', 'BUY', 'Strong bullish structure')


@patch('lyria_bot.core.trade_manager.classify_regime')
@patch('lyria_bot.core.trade_manager.ai_orchestrator.analyze')
def test_run_trade_cycle_hold_signal(mock_analyze, mock_regime, trade_manager_instance):
    """Tests the trade cycle when a HOLD signal is received."""
    tm = trade_manager_instance
    tm.is_connected = True

    # Mock AI to return a HOLD signal
    mock_analyze.return_value = SimpleNamespace(verdict="HOLD", reasoning="Market is consolidating", confidence=.5, provider=None, model=None, prompt_version="test")
    mock_regime.return_value = SimpleNamespace(name="unknown", confidence=.5)

    mock_ohlc_data = MagicMock()
    mock_ohlc_data.empty = False
    tm.fetch_ohlc_data = MagicMock(return_value=mock_ohlc_data)
    tm.get_open_positions = MagicMock(return_value=[])
    tm.execute_trade = MagicMock()

    tm.run_trade_cycle()

    # Assert analysis was still called
    assert len(mock_analyze.call_args_list) == len(tm.symbols)

    # Assert execute_trade should NOT be called
    tm.execute_trade.assert_not_called()
