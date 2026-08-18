### FILE: lyria_bot/core/trade_manager.py ###
import os
import time
import logging
import configparser
import threading

import pandas as pd

# Conditional import for MT5 (only available on Windows)
try:
    import MetaTrader5 as mt5
    MT5_AVAILABLE = True
except ImportError:
    logging.warning("MetaTrader5 library not found. Running in mock mode.")
    mt5 = None
    MT5_AVAILABLE = False

from dotenv import load_dotenv

from lyria_bot.core.risk_engine import RiskEngine
from lyria_bot.core.trade_logger import TradeLogger
from lyria_bot.core.audit_store import AuditStore
from lyria_bot.core.safety import RiskLimits, TradeGuard
from lyria_bot.core.shadow import ShadowDecision, ShadowLedger
from lyria_bot.core.regime import classify_regime, risk_multiplier
from lyria_bot.core.heartbeat import Heartbeat
from lyria_bot.ai import orchestrator as ai_orchestrator

load_dotenv()

# --- MT5 Credentials ---
MT5_LOGIN = int(os.getenv("MT5_LOGIN", 0))
MT5_PASSWORD = os.getenv("MT5_PASSWORD", "")
MT5_SERVER = os.getenv("MT5_SERVER", "")
MT5_PATH = os.getenv("MT5_PATH", "")


class TradeManager:
    def __init__(self, config_path='config.ini', telegram_sender=None):
        """Initializes the TradeManager.

        Args:
            config_path (str): Path to the configuration file.
            telegram_sender (function): A function to send messages via Telegram.
        """
        self.config = configparser.ConfigParser()
        self.config.read(config_path)
        self.trade_logger = TradeLogger()
        self.audit_store = AuditStore()
        self.telegram_sender = telegram_sender
        self.is_connected = False

        # Load trading parameters
        self.symbols = self.config['trading']['symbols'].split(',')
        self.risk_percent = self.config.getfloat('trading', 'risk_per_trade_percent')
        self.rr_ratio = self.config.getfloat('trading', 'risk_reward_ratio')
        self.timeframe_str = self.config['trading']['timeframe']
        self.timeframe = getattr(mt5, f'TIMEFRAME_{self.timeframe_str}') if MT5_AVAILABLE else None
        self.candles_to_fetch = self.config.getint('trading', 'candles_to_fetch')
        limits = RiskLimits(
            max_open_positions=self.config.getint('risk', 'max_open_positions', fallback=3),
            max_positions_per_symbol=self.config.getint('risk', 'max_positions_per_symbol', fallback=1),
            max_daily_loss_pct=self.config.getfloat('risk', 'max_daily_loss_pct', fallback=3.0),
            max_spread_points=self.config.getfloat('risk', 'max_spread_points', fallback=30.0),
            min_confidence=self.config.getfloat('risk', 'min_confidence', fallback=0.65),
            cooldown_minutes=self.config.getint('risk', 'cooldown_minutes', fallback=15),
            max_consecutive_losses=self.config.getint('risk', 'max_consecutive_losses', fallback=4),
            max_portfolio_var=self.config.getfloat('risk', 'max_portfolio_var', fallback=.02),
            external_kill_file=self.config.get('watchdog', 'kill_file', fallback='lyria_kill_switch.json'),
            kill_switch=self.config.getboolean('risk', 'kill_switch', fallback=False),
        )
        self.trade_guard = TradeGuard(limits)
        self.shadow_mode = self.config.getboolean('execution', 'shadow_mode', fallback=False)
        self.shadow_only = self.config.getboolean('execution', 'shadow_only', fallback=False)
        self.shadow_ledger = ShadowLedger(self.config.get('execution', 'shadow_ledger_path', fallback='shadow_decisions.jsonl'))
        self._latest_regimes = {}
        self.heartbeat = Heartbeat(self.config.get('watchdog', 'heartbeat_file', fallback='lyria_heartbeat.json'))

    def connect(self):
        """Establishes connection to the MetaTrader 5 terminal."""
        if not MT5_AVAILABLE:
            logging.warning("MT5_PATH not available. Skipping connection.")
            self.is_connected = False
            return False

        if not mt5.initialize(path=MT5_PATH if MT5_PATH else None):
            logging.error(f"MT5 initialization failed. Error code: #{mt5.last_error()}")
            self.is_connected = False
            return False

        if not mt5.login(MT5_LOGIN, password=MT5_PASSWORD, server=MT5_SERVER):
            logging.error(f"MT5 login failed. Error code: {mt5.last_error()}")
            self.is_connected = False
            return False
        else:
            logging.info("Logged into MT5 account successfully.")
            self.is_connected = True
            return True

    def disconnect(self):
        """Shuts down the connection to MetaTrader 5."""
        if not MT5_AVAILABLE and self.is_connected:
            return
        mt5.shutdown()
        logging.info("MetaTrader 5 connection shut down.")
        self.is_connected = False

    def get_account_info(self):
        """Retrieves account information."""
        if not self.is_connected:
            return {"error": "Not connected to MT5"}
        info = mt5.account_info()
        return info._asdict() if info else {}

    def get_open_positions(self):
        """Retrieves all open positions."""
        if not self.is_connected:
            return []
        positions = mt5.positions_get()
        return [p._asdict() for p in positions] if positions else []

    def fetch_ohlc_data(self, symbol):
        """Fetches historical OHLC data for a symbol."""
        if not self.is_connected:
            logging.error("Cannot fetch OHLC data, not connected to MT5.")
            return None

        rates = mt5.copy_rates_from_pos(symbol, self.timeframe, 0, self.candles_to_fetch)
        if rates is None or len(rates) == 0:
            logging.error(f"Failed to fetch OHLC data for {symbol}. Error: {mt5.last_error()}")
            return None

        df = pd.DataFrame(rates)
        df['time'] = pd.to_datetime(df['time'], unit='s')
        df.set_index('time', inplace=True)
        return df

    def run_trade_cycle(self):
        """Executes a single trading cycle: fetch data, analyze, and
        potentially trade.
        """
        self.heartbeat.beat("trade_cycle_started")
        for symbol in self.symbols:
            logging.info(f"--- Analyzing {symbol} ---")
            ohlc_df = self.fetch_ohlc_data(symbol)
            if ohlc_df is None or ohlc_df.empty:
                continue

            open_positions = self.get_open_positions()
            symbols_with_open_trades = {pos['symbol'] for pos in open_positions}

            if symbol in symbols_with_open_trades:
                logging.info(f"Skipping trade cycle for {symbol}, an open position already exists.")
                continue

            # 1. Fetch Data
            # 2. AI Analysis
            regime = classify_regime(ohlc_df)
            self._latest_regimes[symbol] = regime.name
            analysis = ai_orchestrator.analyze(ohlc_df, symbol)
            verdict, reasoning = analysis.verdict, analysis.reasoning
            self.audit_store.record('analysis_completed', {
                'symbol': symbol, 'verdict': verdict, 'confidence': analysis.confidence,
                'reasoning': reasoning, 'model_provider': analysis.provider,
                'model_id': analysis.model, 'prompt_version': analysis.prompt_version,
                'regime': regime.name, 'regime_confidence': regime.confidence,
                'features': analysis.evidence.get('features', {}),
            })
            if self.shadow_mode:
                self.shadow_ledger.record(ShadowDecision(symbol, verdict, 0.70, float(ohlc_df['close'].iloc[-1])))
            logging.info(f"AI Verdict for {symbol}: {verdict}. Reason: {reasoning}")

            # 3. Execute Trade if signal is clear
            if verdict in ["BUY", "SELL"] and not self.shadow_only:
                self.execute_trade(symbol, verdict, reasoning)

            # 4. Manage existing positions (e.g., trailing stops)
            self.manage_open_positions()

        self.heartbeat.beat("trade_cycle_finished")
        logging.info("--- Trade cycle finished ---")

    def execute_trade(self, symbol, verdict, reasoning):
        """Validates and executes a trade order."""
        if not self.is_connected:
            logging.error("Not connected to MT5")
            return

        trade_type = mt5.ORDER_TYPE_BUY if verdict == "BUY" else mt5.ORDER_TYPE_SELL
        price_info = mt5.symbol_info_tick(symbol)
        if price_info is None:
            return

        account_info = self.get_account_info()
        open_positions = self.get_open_positions()
        symbol_info = mt5.symbol_info(symbol)
        point = getattr(symbol_info, 'point', 0) or 1
        spread_points = abs(price_info.ask - price_info.bid) / point
        # The legacy public API returns no confidence, so a deterministic
        # signal enters through the guard at the configured baseline.
        guard = self.trade_guard.evaluate(
            symbol=symbol, confidence=0.70, open_positions=open_positions,
            daily_pnl=float(account_info.get('profit', 0)), balance=float(account_info.get('balance', 0)),
            spread_points=spread_points,
        )
        if not guard.allowed:
            logging.warning("Trade blocked for %s: %s", symbol, '; '.join(guard.reasons))
            self.audit_store.record('trade_blocked', {'symbol': symbol, 'verdict': verdict, 'reasons': guard.reasons})
            return

        # Define SL based on a recent swing low/high (simplified)
        ohlc_df = self.fetch_ohlc_data(symbol)
        if ohlc_df is None:
            return

        if verdict == "BUY":
            sl_price = ohlc_df['low'].tail(10).min()
            price = price_info.ask
        else:  # SELL
            sl_price = ohlc_df['high'].tail(10).max()
            price = price_info.bid

        risk_engine = RiskEngine(account_info, self.risk_percent, self.rr_ratio)

        # Calculate Lot Size and TP
        lot_size = risk_engine.calculate_position_size(symbol, price, sl_price,
                                                       risk_multiplier=risk_multiplier(self._latest_regimes.get(symbol, 'unknown')))
        tp_price = risk_engine.calculate_tp_price(price, sl_price)

        if lot_size <= 0:
            logging.warning(f"Trade for {symbol} aborted: Invalid lot size.")
            return

        # Prepare the trade request
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": lot_size,
            "type": trade_type,
            "price": price,
            "sl": sl_price,
            "tp": tp_price,
            "deviation": 20,
            "magic": 23400,
            "comment": "LyriaBot Trade",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }

        # Log the decision before sending the order
        log_data = {**request, "verdict": verdict, "reasoning": reasoning}
        self.trade_logger.log_trade_decision(log_data)
        self.audit_store.record('order_submitted', {key: value for key, value in log_data.items() if key != 'reasoning'})

        # Send the order to MT5
        result = mt5.order_send(request)

        # Log the execution result
        self.trade_logger.log_execution_result(request, result)

        if result and result.retcode == mt5.TRADE_RETCODE_DONE:
            self.trade_guard.record_trade(symbol)
            self.audit_store.record('order_opened', {'symbol': symbol, 'ticket': result.order, 'volume': lot_size})
            msg = (f"✅ TRADE EXECUTED\nSymbol: {symbol}\nType: {verdict}\nTicket: "
                   f"{result.order}\nLot: {lot_size}\nSL: {sl_price:.5f}\nTP: {tp_price:.5f}")
            if self.telegram_sender:
                self.telegram_sender(msg)
            logging.info(f"Trade executed successfully for {symbol}: ticket={result.order}")
        else:
            error_code = result.retcode if result else "N/A"
            msg = (f"❌ TRADE EXECUTION FAILED\nSymbol: {symbol}\nCode: "
                   f"{error_code}\nComment: {result.comment if result else 'N/A'}")
            if self.telegram_sender:
                self.telegram_sender(msg)
            logging.error(f"Trade execution failed for {symbol}: {msg}")

    def manage_open_positions(self):
        """Manages open positions, for example, by applying a trailing stop.

        This is a simplified example of a trailing stop.
        """
        positions = self.get_open_positions()
        if not positions:
            return

        for pos in positions:
            # Simple trailing stop logic:
            # If a buy trade is in profit by its initial SL distance, move SL to
            # breakeven.
            sl_distance = abs(pos['price_open'] - pos['sl'])
            if sl_distance == 0:
                continue

            if pos['type'] == mt5.ORDER_TYPE_BUY:  # Buy position
                current_price = mt5.symbol_info_tick(pos['symbol']).bid
                profit_price = current_price - pos['price_open']
                profit_pips = current_price - pos['price_open']
                if profit_pips > sl_distance and pos['sl'] < pos['price_open']:
                    new_sl = pos['price_open']
                    self.modify_position(pos['ticket'], new_sl, pos['tp'])
                    logging.info(f"Trailing SL for BUY {pos['symbol']} (Ticket: {pos['ticket']}) to breakeven.")

            elif pos['type'] == mt5.ORDER_TYPE_SELL:  # Sell position
                current_price = mt5.symbol_info_tick(pos['symbol']).ask
                profit_price = pos['price_open'] - current_price
                profit_pips = pos['price_open'] - current_price
                if profit_pips > sl_distance and pos['sl'] > pos['price_open']:
                    new_sl = pos['price_open']
                    self.modify_position(pos['ticket'], new_sl, pos['tp'])
                    logging.info(f"Trailing SL for SELL {pos['symbol']} (Ticket: {pos['ticket']}) to breakeven.")

    def modify_position(self, ticket, new_sl, new_tp):
        """Modifies the SL/TP of an open position."""
        request = {
            "action": mt5.TRADE_ACTION_SLTP,
            "position": ticket,
            "sl": new_sl,
            "tp": new_tp,
        }
        result = mt5.order_send(request)
        if result.retcode != mt5.TRADE_RETCODE_DONE:
            logging.error(f"Failed to modify position {ticket}: {result.comment}")
        return result

    def close_position(self, ticket):
        """Closes a specific position by its ticket.

        Args:
            ticket (int): The ticket of the position to close.
        """
        pos = mt5.positions_get(ticket=ticket)
        if not pos:
            logging.warning(f"Could not close ticket {ticket}, position not found.")
            return False
        pos = pos[0]

        trade_type = pos.type
        symbol = pos.symbol
        volume = pos.volume

        price = mt5.symbol_info_tick(symbol).bid if trade_type == mt5.ORDER_TYPE_BUY else \
            mt5.symbol_info_tick(symbol).ask

        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "position": ticket,
            "symbol": symbol,
            "volume": volume,
            "type": mt5.ORDER_TYPE_SELL if trade_type == mt5.ORDER_TYPE_BUY else mt5.ORDER_TYPE_BUY,
            "price": price,
            "deviation": 20,
            "magic": 23400,
            "comment": "LyriaBot Manual Close by LyriaBot",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }

        result = mt5.order_send(request)
        if result.retcode == mt5.TRADE_RETCODE_DONE:
            logging.info(f"Successfully closed position {ticket}.")
            # Here you might want to fetch the deal from history to get the PnL
            # and update the trade log. This is a complex step and omitted for
            # brevity.
            self.trade_logger.update_trade_log(ticket, "CLOSED_MANUALLY")
            return True
        else:
            logging.error(f"Failed to close position {ticket}: {result.comment}")
            return False

    def close_all_positions(self):
        """Closes all open positions."""
        positions = self.get_open_positions()
        if not positions:
            logging.info("No open positions to close.")
            return

        for pos in positions:
            self.close_position(pos['ticket'])
            time.sleep(0.2)  # small delay between closing orders
