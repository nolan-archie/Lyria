### FILE: lyria_bot/core/trade_logger.py ###
import csv
import os
import logging
from datetime import datetime


class TradeLogger:
    def __init__(self, file_path='trade_log.csv'):
        """Initializes the TradeLogger.

        Args:
            file_path (str): The path to the CSV log file.
        """
        self.file_path = file_path
        self.fieldnames = [
            'timestamp', 'symbol', 'trade_type', 'lot_size',
            'entry_price', 'sl_price', 'tp_price', 'verdict',
            'reasoning', 'status', 'ticket', 'pnl'
        ]
        self._initialize_file()

    def _initialize_file(self):
        """Creates the CSV file with a header if it doesn't exist."""
        if not os.path.exists(self.file_path):
            try:
                with open(self.file_path, 'w', newline='') as csvfile:
                    writer = csv.DictWriter(csvfile, fieldnames=self.fieldnames)
                    writer.writeheader()
                logging.info(f"Trade log file created at: {self.file_path}")
            except IOError as e:
                logging.error(f"Failed to create trade log file: {e}")

    def log_trade_decision(self, trade_data: dict):
        """Logs the data for a trade decision before execution.

        Args:
            trade_data (dict): A dictionary containing all trade parameters.
        """
        log_entry = {
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'symbol': trade_data.get('symbol'),
            'trade_type': trade_data.get('type'),
            'lot_size': trade_data.get('volume'),
            'entry_price': trade_data.get('price'),
            'sl_price': trade_data.get('sl'),
            'tp_price': trade_data.get('tp'),
            'verdict': trade_data.get('verdict'),
            'reasoning': trade_data.get('reasoning'),
            'status': 'PENDING_EXECUTION',
            'ticket': 'N/A',
            'pnl': 'N/A'
        }
        self._append_to_log(log_entry)
        return log_entry

    def log_execution_result(self, trade_data: dict, result):
        """Logs the result of a trade execution attempt.

        Args:
            trade_data (dict): The original trade request data.
            result (dict): The result object from MetaTrader5.

        Returns:
            dict: The completed log entry.
        """
        if result is None:
            status = "EXECUTION_FAILED_NO_RESULT"
            ticket = "N/A"
        elif result.retcode == 10009:  # 10009 is "Done"
            status = "OPEN"
            ticket = result.order
        else:
            status = f"EXECUTION_FAILED_{result.retcode}"
            ticket = "N/A"
            logging.error(f"Trade execution failed for {trade_data.get('symbol')}: {result.comment}")

        log_entry = {
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'symbol': trade_data.get('symbol'),
            'trade_type': trade_data.get('type'),
            'lot_size': trade_data.get('volume'),
            'entry_price': trade_data.get('price'),
            'sl_price': trade_data.get('sl'),
            'tp_price': trade_data.get('tp'),
            'status': status,
            'ticket': ticket
        }
        self._append_to_log(log_entry)
        return log_entry

    def update_trade_log(self, ticket, status, pnl=None):
        """Updates an existing trade log entry, e.g., after it's closed.

        Args:
            ticket (int): The ticket number to identify the log entry.
            status (str): The new status (e.g., 'CLOSED').
            pnl (float, optional): The profit or loss of the trade.
        """
        rows = []
        try:
            with open(self.file_path, 'r', newline='') as csvfile:
                reader = csv.DictReader(csvfile)
                for row in reader:
                    if row['ticket'] == str(ticket):
                        row['status'] = status
                        if pnl is not None:
                            row['pnl'] = str(pnl)
                        logging.info(f"Updating log for ticket {ticket}: status={status}, pnl={pnl}")
                    rows.append(row)
        except FileNotFoundError:
            logging.error("Cannot update trade log. No file found.")
            return

        with open(self.file_path, 'w', newline='') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=self.fieldnames)
            writer.writeheader()
            writer.writerows(rows)

    def _append_to_log(self, log_entry: dict):
        """Appends a single row to the CSV log file, e.g., updates an
        existing trade log entry.

        Args:
            log_entry (dict): The row of data to append.
        """
        try:
            with open(self.file_path, 'a', newline='') as csvfile:
                writer = csv.DictWriter(csvfile, fieldnames=self.fieldnames)
                writer.writerow(log_entry)
        except IOError as e:
            logging.error(f"Failed to write to log file: {e}")
