### FILE: lyria_bot/core/risk_engine.py ###
import logging
from dataclasses import dataclass
from decimal import Decimal, ROUND_DOWN


@dataclass(frozen=True)
class InstrumentSpec:
    """Broker instrument metadata used for an accurate volume calculation."""
    tick_size: float
    tick_value: float
    volume_min: float = 0.01
    volume_max: float = 100.0
    volume_step: float = 0.01


class RiskEngine:
    def __init__(self, account_info, risk_percent, rr_ratio):
        """Initializes the Risk Management Engine.

        Args:
            account_info (dict): Dictionary containing account details from MT5.
            risk_percent (float): The percentage of account balance to risk per trade.
            rr_ratio (float): The risk-to-reward ratio for setting TP.
        """
        self.balance = account_info.get('balance', 0)
        self.currency = account_info.get('currency', 'USD')
        self.risk_percent = risk_percent
        self.rr_ratio = rr_ratio

    def calculate_position_size(self, symbol: str, entry_price: float, sl_price: float, instrument: InstrumentSpec | None = None, risk_multiplier: float = 1.0):
        """Calculates the appropriate position size (lot size) for a trade.

        Args:
            symbol (str): The trading symbol (e.g., 'EURUSD').
            entry_price (float): The intended entry price.
            sl_price (float): The intended stop-loss price.

        Returns:
            float: The calculated lot size, or 0.0 if calculation fails.
        """
        if entry_price <= 0 or sl_price <= 0 or self.balance <= 0 or self.risk_percent <= 0 or risk_multiplier <= 0:
            logging.warning("Cannot calculate position size: Invalid entry or SL price.")
            return 0.0

        trade_type = "BUY" if entry_price < sl_price else "SELL"

        # Determine if it's a buy or sell to correctly calculate SL pips
        risk_amount = self.balance * (self.risk_percent / 100) * min(1.0, risk_multiplier)

        # Prefer broker-provided tick economics. It works for FX, metals,
        # indices, and CFDs and avoids the old fixed $10/pip assumption.
        if instrument:
            if instrument.tick_size <= 0 or instrument.tick_value <= 0 or instrument.volume_step <= 0:
                logging.warning("Invalid instrument specification for %s.", symbol)
                return 0.0
            price_distance = abs(Decimal(str(entry_price)) - Decimal(str(sl_price)))
            ticks = price_distance / Decimal(str(instrument.tick_size))
            raw_lots = Decimal(str(risk_amount)) / (ticks * Decimal(str(instrument.tick_value))) if ticks else Decimal("0")
            # Decimal avoids flooring 1.0000000000000002 / 0.01 to 0.99.
            step = Decimal(str(instrument.volume_step))
            raw = raw_lots
            rounded = (raw / step).to_integral_value(rounding=ROUND_DOWN) * step
            rounded_float = float(min(Decimal(str(instrument.volume_max)), rounded))
            return rounded_float if rounded_float >= instrument.volume_min else 0.0

        # Legacy fallback for callers without broker metadata.
        sl_pips = abs(Decimal(str(entry_price)) - Decimal(str(sl_price)))

        # This is a simplification. A robust calculation needs the tick size and tick value
        # for the specific symbol, which can be fetched from MT5.
        # For many pairs, 1 pip = 0.0001. For JPY pairs, 1 pip = 0.01.
        point_value = Decimal("0.0001")
        if "JPY" in symbol.upper():
            point_value = Decimal("0.01")

        # Calculate how many pips are in our SL distance
        sl_distance_pips = sl_pips / point_value

        # A more robust solution would query MT5 for symbol size and conversion rates.
        # This assumes a standard account where 1 lot = 100,000 units and the
        # quote currency is USD.
        value_per_pip_per_lot = Decimal("10.0")

        if sl_distance_pips == 0:
            logging.warning("Stop loss distance is zero. Cannot calculate position size.")
            return 0.0

        # Calculate lot size
        lot_size = Decimal(str(risk_amount)) / (sl_distance_pips * value_per_pip_per_lot)

        # MT5 requires a specific lot increments (e.g., 0.01), we round down to be safe.
        # This assumes a minimum lot of 0.01. This should be queried from the symbol info.
        min_lot = 0.01
        lot_step = 0.01
        step = Decimal(str(lot_step))
        lot_size = (lot_size / step).to_integral_value(rounding=ROUND_DOWN) * step
        lot_size = float(lot_size)
        if lot_size < min_lot:
            return 0.0

        logging.info(f"Risk Calculation for {symbol} (trade_type={trade_type}):")
        logging.info(f"  Account Balance: {self.balance:.2f} {self.currency}")
        logging.info(f"  Risk Amount: {risk_amount:.2f} {self.currency}")
        logging.info(f"  SL Distance: {sl_distance_pips:.2f} pips")
        logging.info(f"  Calculated Lot Size: {lot_size:.2f}")

        return lot_size

    def calculate_tp_price(self, entry_price, sl_price):
        """Calculates the take-profit price based on the risk-reward ratio.

        Args:
            entry_price (float): The trade entry price.
            sl_price (float): The trade stop-loss price.

        Returns:
            float: The calculated take-profit price.
        """
        sl_distance = abs(entry_price - sl_price)

        if entry_price > sl_price:
            # This is a buy trade
            tp_price = entry_price + (sl_distance * self.rr_ratio)
        else:
            # This is a sell trade
            tp_price = entry_price - (sl_distance * self.rr_ratio)

        return tp_price
