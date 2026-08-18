from datetime import datetime, timedelta, timezone
import json

from lyria_bot.core.heartbeat import Heartbeat
from lyria_bot.core.safety import RiskLimits, TradeGuard
from lyria_bot.watchdog import trip


def test_external_watchdog_trip_blocks_new_orders(tmp_path):
    kill_file = tmp_path / "kill.json"
    trip(kill_file, "test")
    guard = TradeGuard(RiskLimits(external_kill_file=str(kill_file)))
    result = guard.evaluate(symbol="EURUSD", confidence=.9, open_positions=[], daily_pnl=0, balance=1000)
    assert not result.allowed
    assert "external watchdog kill switch is tripped" in result.reasons


def test_heartbeat_reports_age(tmp_path):
    heartbeat = Heartbeat(tmp_path / "heartbeat.json")
    heartbeat.beat()
    assert heartbeat.age_seconds() is not None
