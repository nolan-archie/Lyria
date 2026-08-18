"""Independent watchdog service; run separately from the scheduler process."""
from __future__ import annotations

import argparse
import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path

from lyria_bot.core.heartbeat import Heartbeat


def trip(kill_path: Path, reason: str) -> None:
    kill_path.write_text(json.dumps({"tripped_at": datetime.now(timezone.utc).isoformat(), "reason": reason}))
    logging.critical("WATCHDOG TRIPPED: %s", reason)


def run(heartbeat_path: str, kill_path: str, timeout_seconds: int, interval_seconds: int) -> None:
    heartbeat, kill = Heartbeat(heartbeat_path), Path(kill_path)
    while True:
        age = heartbeat.age_seconds()
        if age is None or age > timeout_seconds:
            trip(kill, f"heartbeat stale for {age if age is not None else 'unknown'} seconds")
        time.sleep(interval_seconds)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--heartbeat", default="lyria_heartbeat.json")
    parser.add_argument("--kill-file", default="lyria_kill_switch.json")
    parser.add_argument("--timeout-seconds", type=int, default=1200)
    parser.add_argument("--interval-seconds", type=int, default=10)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
    run(args.heartbeat, args.kill_file, args.timeout_seconds, args.interval_seconds)
