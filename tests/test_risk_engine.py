### FILE: lyria_bot/tests/test_risk_engine.py ###
import pytest

from lyria_bot.core.risk_engine import RiskEngine


@pytest.fixture
def mock_account_info():
    """Provides a mock account info dictionary."""
    return {
        "balance": 10000.0,
        "equity": 10000.0,
        "currency": "USD"
    }


def test_calculate_position_size_buy(mock_account_info):
    """Tests position size calculation for a BUY trade on a EURUSD pair."""
    engine = RiskEngine(mock_account_info, risk_percent=1.0, rr_ratio=3.0)

    entry_price = 1.1000
    sl_price = 1.0990  # 10 pips risk

    # 1% risk on $10,000 is $100.
    # SL is 10 pips (1.1000 - 1.0990).
    # At a standard $10/pip per lot, risking $100 over 10 pips = 1.0 lot.

    lot_size = engine.calculate_position_size("EURUSD", entry_price, sl_price)
    assert lot_size == pytest.approx(1.0)


def test_legacy_position_size_does_not_under_round_exact_lot(mock_account_info):
    """Regression: binary float flooring previously turned 1.00 into 0.99."""
    engine = RiskEngine(mock_account_info, risk_percent=1.0, rr_ratio=3.0)
    assert engine.calculate_position_size("EURUSD", 1.1000, 1.0990) == pytest.approx(1.0)


def test_calculate_position_size_sell_jpy(mock_account_info):
    """Tests position size calculation for a SELL trade on a JPY pair."""
    engine = RiskEngine(mock_account_info, risk_percent=1.0, rr_ratio=2.0)

    entry_price = 145.50
    sl_price = 145.00  # 50 pips risk

    # 1% risk on $10,000 is $100.
    # SL is 50 pips (145.50 - 145.00) = 0.50.
    # This test is simplified as what is being tested.
    # But the logic flow is what's being tested here.

    lot_size = engine.calculate_position_size("USDJPY", entry_price, sl_price)
    # With value_per_pip * $10 = 0.2 lots.
    assert lot_size == pytest.approx(0.2)


def test_calculate_tp_price_buy(mock_account_info):
    """Tests TP calculation for a BUY trade."""
    engine = RiskEngine(mock_account_info, risk_percent=1.0, rr_ratio=3.0)
    entry_price = 145.50
    sl_price = 145.00

    tp_price = engine.calculate_tp_price(entry_price, sl_price)
    # sl_distance = 0.50 -> tp = entry_price + (sl_distance * 3) = 147.00
    expected_tp = entry_price + (sl_distance := abs(entry_price - sl_price)) * 3
    assert tp_price == pytest.approx(expected_tp)


def test_calculate_tp_price_sell(mock_account_info):
    """Tests TP calculation for a SELL trade."""
    engine = RiskEngine(mock_account_info, risk_percent=1.0, rr_ratio=2.0)
    entry_price = 1.1000
    sl_price = 1.1050

    tp_price = engine.calculate_tp_price(entry_price, sl_price)
    sl_distance = abs(sl_price - entry_price)
    expected_tp = entry_price - (sl_distance * 2)
    assert tp_price == pytest.approx(expected_tp)


def test_zero_risk_returns_no_trade(mock_account_info):
    """Zero risk must never silently turn into a minimum-size live trade."""
    engine = RiskEngine(mock_account_info, risk_percent=0.0, rr_ratio=2.0)
    lot_size = engine.calculate_position_size("EURUSD", 1.1000, 1.0990)
    assert lot_size == pytest.approx(0.0)
