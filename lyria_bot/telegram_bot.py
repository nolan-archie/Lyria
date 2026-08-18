### FILE: lyria_bot/telegram_bot.py ###
import os
import logging

from telegram import Bot
from telegram.ext import Updater, CommandHandler, MessageHandler, Filters, CallbackContext

from dotenv import load_dotenv

load_dotenv()

TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")


class TelegramBot:
    def __init__(self):
        """Initializes the Telegram Bot.

        Raises:
            ValueError: If the Telegram token or chat ID is not found in
                environment variables.
        """
        if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
            raise ValueError("Telegram token or chat ID not found in environment variables.")

        self.bot = Bot(token=TELEGRAM_TOKEN)
        self.updater = Updater(token=TELEGRAM_TOKEN, use_context=True)
        self.dispatcher = self.updater.dispatcher
        self.trade_manager = None

        # Register handlers
        self.dispatcher.add_handler(CommandHandler("start", self.start_command))
        self.dispatcher.add_handler(CommandHandler("status", self.status_command))
        self.dispatcher.add_handler(CommandHandler("closeall", self.close_all_command))
        self.dispatcher.add_handler(MessageHandler(Filters.text & ~Filters.command, self.handle_message))

    def set_trade_manager(self, tm):
        """Sets the TradeManager instance for the bot to interact with."""
        self.trade_manager = tm

    def start(self):
        """Starts the bot's polling thread."""
        self.updater.start_polling()
        logging.info("Telegram bot is now online and operational.")
        self.send_message("LyriaBot is online.")

    def stop(self):
        """Stops the bot."""
        self.updater.stop()
        logging.info("Telegram bot has stopped.")

    def send_message(self, text):
        """Sends a message to the configured chat ID."""
        try:
            self.bot.send_message(chat_id=TELEGRAM_CHAT_ID, text=text)
        except Exception as e:
            logging.error(f"Failed to send Telegram message: {e}")

    # --- Command Handlers ---
    def start_command(self, update, context: CallbackContext):
        update.message.reply_text(
            "I am connected and ready.\n"
            "/status - Get account status and open positions.\n"
            "/closeall - Close all open positions.\n"
            "You can also send manual orders, e.g.:\n"
            "'BUY EURUSD 0.1'\n"
            "'SELL GBPJPY 0.05'\n"
            "'CLOSE EURUSD'"
        )

    def status_command(self, update, context: CallbackContext):
        if not self._check_tm_and_connection(update):
            return

        account_info = self.trade_manager.get_account_info()
        positions = self.trade_manager.get_open_positions()

        status_msg = "--- Account Status ---\n"
        status_msg += f"Balance: {account_info.get('balance', 0):.2f}\n"
        status_msg += f"Equity: {account_info.get('equity', 0):.2f}\n"
        status_msg += f"Profit: {account_info.get('profit', 0):.2f}\n"

        if positions:
            status_msg += "\n--- Open Positions ---\n"
            for pos in positions:
                pos_type = "BUY" if pos['type'] == 0 else "SELL"
                status_msg += (f"{pos['symbol']} {pos_type} {pos['volume']} lots "
                               f"(Ticket: {pos['ticket']}) P/L: {pos['profit']:.2f}\n")
        else:
            status_msg += "\nNo open positions."

        update.message.reply_text(status_msg)

    def close_all_command(self, update, context: CallbackContext):
        if not self._check_tm_and_connection(update):
            return
        update.message.reply_text("Closing all open positions...")
        self.trade_manager.close_all_positions()
        update.message.reply_text("All positions have been instructed to close.")

    def handle_message(self, update, context: CallbackContext):
        """Handles manual trade commands sent as text messages."""
        if not self._check_tm_and_connection(update):
            return

        text = update.message.text.upper().split()
        try:
            command = text[0]
            # Expected formats:
            # BUY SYMBOL LOTS -> e.g., BUY EURUSD 0.1
            # SELL SYMBOL LOTS -> e.g., SELL GBPJPY 0.05
            # CLOSE SYMBOL -> e.g., CLOSE EURUSD

            if command in ["BUY", "SELL"] and len(text) == 3:
                symbol = text[1]
                lots = float(text[2])
                update.message.reply_text(f"Received manual order: {command} {symbol} {lots} lots")
                # In a real implementation, you would call a specific method on
                # trade_manager for this. This feature is a placeholder for
                # execution.
                update.message.reply_text("Manual order execution not fully implemented for direct commands.")

            elif command == "CLOSE" and len(text) == 2:
                symbol_to_close = text[1]
                positions = self.trade_manager.get_open_positions()
                ticket_to_close = None
                for pos in positions:
                    if pos['symbol'] == symbol_to_close:
                        ticket_to_close = pos['ticket']
                        break

                if ticket_to_close:
                    update.message.reply_text(f"Closing position for {symbol_to_close}...")
                    self.trade_manager.close_position(ticket_to_close)
                else:
                    update.message.reply_text(f"No open position found for {symbol_to_close}.")

            else:
                update.message.reply_text(
                    "Invalid command format. Please use a valid format:\n"
                    "'BUY SYMBOL LOTS', 'SELL SYMBOL LOTS', or 'CLOSE SYMBOL'."
                )

        except (ValueError, IndexError) as e:
            update.message.reply_text(f"Error parsing command: {e}. Please use a valid format.")

    def _check_tm_and_connection(self, update):
        """Helper to check if TradeManager is available and connected."""
        if not self.trade_manager:
            update.message.reply_text("TradeManager is not available.")
            return False

        if not self.trade_manager.is_connected:
            update.message.reply_text("Not connected to MT5. Attempting to connect...")
            if not self.trade_manager.connect():
                update.message.reply_text("Failed to connect to MT5. Cannot process command.")
                return False
        return True
