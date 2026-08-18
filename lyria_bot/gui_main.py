### FILE: lyria_bot/gui_main.py ###
import sys
import logging
import threading

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QGridLayout, QTableWidget, QTableWidgetItem,
    QTextEdit, QTabWidget, QGroupBox, QHeaderView
)
from PyQt5.QtCore import QThread, pyqtSignal, QTimer, QObject
from PyQt5.QtGui import QColor

from dotenv import load_dotenv

# Add project root to path to allow imports
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from lyria_bot.core.trade_manager import TradeManager
from lyria_bot.core.feedback_analyzer import FeedbackAnalyzer

load_dotenv()

# Setup basic logging to console
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')


# --- Custom logging handler to emit signals to a QTextEdit in a thread-safe way ---
class QTextEditLogger(logging.Handler, QObject):
    log_signal = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        QObject.__init__(self)

    def emit(self, record):
        msg = self.format(record)
        self.log_signal.emit(msg)


# --- Worker Thread for Long-Running Tasks ---
class Worker(QThread):
    log_message = pyqtSignal(str)
    account_info_updated = pyqtSignal(dict)
    positions_updated = pyqtSignal(list)
    finished = pyqtSignal()

    def __init__(self, trade_manager):
        super().__init__()
        self.trade_manager = trade_manager
        self.is_running = True

    def run(self):
        """Main loop for the worker thread."""
        while self.is_running and self.trade_manager.is_connected:
            try:
                acc_info = self.trade_manager.get_account_info()
                if acc_info:
                    self.account_info_updated.emit(acc_info)
                positions = self.trade_manager.get_open_positions()
                self.positions_updated.emit(positions)
            except Exception as e:
                self.log_message.emit(f"Error in worker thread: {e}")

            # Sleep for a while before the next update interval
            self.sleep(5)  # 5-second refresh interval

        self.finished.emit()

    def stop(self):
        """Stops the worker thread."""
        self.is_running = False


# --- Main GUI Window ---
class LyriaBotGUI(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("LyriaBot Control Panel")
        self.setGeometry(100, 100, 1200, 800)
        self.trade_manager = None
        self.worker = None

        # Initialize TradeManager (without connecting yet)
        self.trade_manager = TradeManager()

        # Main widget and layout
        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)

        # Create tabs
        self.create_dashboard_tab()
        self.create_log_tab()
        self.create_analysis_tab()

        self.show()

    def create_dashboard_tab(self):
        """Creates the main dashboard tab with controls and data display."""
        dashboard_widget = QWidget()
        main_layout = QGridLayout()

        # --- Left Panel: Controls ---
        control_panel = QGroupBox("Controls")
        control_layout = QVBoxLayout()

        self.connect_btn = QPushButton("Connect to MT5")
        self.connect_btn.clicked.connect(self.toggle_connection)

        self.run_cycle_btn = QPushButton("Run Manual Trade Cycle")
        self.run_cycle_btn.clicked.connect(self.run_manual_cycle)
        self.run_cycle_btn.setEnabled(False)

        self.close_all_btn = QPushButton("Close All Positions")
        self.close_all_btn.setStyleSheet("background-color: #CAC450; color: white;")
        self.close_all_btn.clicked.connect(self.close_all_positions)
        self.close_all_btn.setEnabled(False)

        control_layout.addWidget(self.connect_btn)
        control_layout.addWidget(self.run_cycle_btn)
        control_layout.addWidget(self.close_all_btn)
        control_layout.addStretch(1)
        control_panel.setLayout(control_layout)

        # --- Right Panel: Data Display ---
        data_panel = QWidget()
        data_layout = QVBoxLayout()

        # Account Info
        account_group = QGridLayout()
        self.balance_label = QLabel("Balance: N/A")
        self.equity_label = QLabel("Equity: N/A")
        self.profit_label = QLabel("Floating P/L: N/A")
        self.margin_label = QLabel("Margin: N/A")
        account_group.addWidget(QLabel("<b>Account Status</b>"), 0, 0, 1, 2)
        account_group.addWidget(self.balance_label, 1, 0)
        account_group.addWidget(self.equity_label, 1, 1)
        account_group.addWidget(self.profit_label, 2, 0)
        account_group.addWidget(self.margin_label, 2, 1)

        # Positions Table
        self.positions_table = QTableWidget()
        self.positions_table.setColumnCount(8)
        self.positions_table.setHorizontalHeaderLabels(
            ["Ticket", "Symbol", "Type", "Volume", "Open Price", "SL", "TP", "Profit"]
        )
        self.positions_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)

        data_layout.addLayout(account_group)
        data_layout.addWidget(QLabel("<b>Open Positions</b>"))
        data_layout.addWidget(self.positions_table)
        data_panel.setLayout(data_layout)

        main_layout.addWidget(control_panel, 0, 0, 1, 1)
        main_layout.addWidget(data_panel, 0, 1, 1, 2)

        dashboard_widget.setLayout(main_layout)
        self.tabs.addTab(dashboard_widget, "Dashboard")

    def create_log_tab(self):
        """Creates the tab to display application logs."""
        log_widget = QWidget()
        layout = QVBoxLayout()
        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        layout.addWidget(self.log_box)
        log_widget.setLayout(layout)
        self.tabs.addTab(log_widget, "Logs")

        # Redirect logging to the text box
        log_handler = QTextEditLogger()
        log_handler.log_signal.connect(self.log_message)
        logging.getLogger().addHandler(log_handler)
        logging.getLogger().setLevel(logging.INFO)

    def create_analysis_tab(self):
        """Creates the tab for performance analysis."""
        analysis_widget = QWidget()
        layout = QVBoxLayout()

        self.analyze_btn = QPushButton("Analyze Trade Log Performance")
        self.analyze_btn.clicked.connect(self.run_performance_analysis)

        self.analysis_results_text = QTextEdit()
        self.analysis_results_text.setReadOnly(True)

        layout.addWidget(self.analyze_btn)
        layout.addWidget(self.analysis_results_text)
        analysis_widget.setLayout(layout)

        self.tabs.addTab(analysis_widget, "Performance Analysis")

    def toggle_connection(self):
        """Connects or disconnects from MT5."""
        if not self.trade_manager.is_connected:
            self.log_message("Connecting to MT5...")
            if self.trade_manager.connect():
                self.log_message("Successfully connected to MT5.")
                self.connect_btn.setText("Disconnect from MT5")
                self.connect_btn.setStyleSheet("background-color: #4CAF50; color: white;")
                self.run_cycle_btn.setEnabled(True)
                self.close_all_btn.setEnabled(True)
                # Start the background worker
                self.start_worker()
            else:
                self.log_message("Failed to connect to MT5. Check credentials and terminal status.")
        else:
            self.log_message("Disconnecting from MT5...")
            if self.worker:
                self.worker.stop()
            self.trade_manager.disconnect()
            self.connect_btn.setText("Connect to MT5")
            self.connect_btn.setStyleSheet("")
            self.run_cycle_btn.setEnabled(False)
            self.close_all_btn.setEnabled(False)

    def start_worker(self):
        """Initializes and starts the background worker thread."""
        self.worker = Worker(self.trade_manager)
        self.worker.log_message.connect(self.log_message)
        self.worker.account_info_updated.connect(self.update_account_info)
        self.worker.positions_updated.connect(self.update_positions_table)
        self.worker.finished.connect(self.on_worker_finished)
        self.worker.start()
        self.log_message("Background monitoring worker thread started.")

    def on_worker_finished(self):
        self.log_message("Background monitoring thread finished.")
        self.worker = None

    def run_manual_cycle(self):
        """Manually triggers one trade analysis cycle."""
        self.log_message("Starting manual trade cycle...")
        # Run in a separate thread to avoid freezing the GUI
        cycle_thread = threading.Thread(target=self.trade_manager.run_trade_cycle, daemon=True)
        cycle_thread.start()

    def close_all_positions(self):
        """Closes all open positions."""
        self.log_message("Attempting to close all open positions...")
        self.trade_manager.close_all_positions()

    def run_performance_analysis(self):
        """Runs the feedback analyzer and displays results."""
        self.log_message("Running performance analysis...")
        analyzer = FeedbackAnalyzer()
        metrics = analyzer.analyze_performance()

        report = "--- Performance Analysis Report ---\n\n"
        if "error" in metrics:
            report += metrics["error"]
        else:
            for key, value in metrics.items():
                report += f"{key.replace('_', ' ').title()}: {value}\n"

        self.analysis_results_text.setText(report)
        self.log_message("Performance analysis complete.")

    def log_message(self, message):
        """Appends a message to the log box."""
        self.log_box.append(message)

    def update_account_info(self, info):
        """Updates account info labels with current data."""
        balance = info.get('balance', 0)
        equity = info.get('equity', 0)
        profit = info.get('profit', 0)
        margin = info.get('margin', 0)

        self.balance_label.setText(f"Balance: {balance:.2f}")
        self.equity_label.setText(f"Equity: {equity:.2f}")
        self.margin_label.setText(f"Margin: {margin:.2f}")

        if profit >= 0:
            self.profit_label.setStyleSheet("color: green;")
        else:
            self.profit_label.setStyleSheet("color: red;")
        self.profit_label.setText(f"Floating P/L: {profit:.2f}")

    def update_positions_table(self, positions):
        """Updates the positions table with current data."""
        self.positions_table.setRowCount(len(positions))
        for row, pos in enumerate(positions):
            pos_type = "BUY" if pos['type'] == 0 else "SELL"
            self.positions_table.setItem(row, 0, QTableWidgetItem(str(pos['ticket'])))
            self.positions_table.setItem(row, 1, QTableWidgetItem(pos['symbol']))
            self.positions_table.setItem(row, 2, QTableWidgetItem(pos_type))
            self.positions_table.setItem(row, 3, QTableWidgetItem(str(pos['volume'])))
            self.positions_table.setItem(row, 4, QTableWidgetItem(f"{pos['price_open']:.5f}"))
            self.positions_table.setItem(row, 5, QTableWidgetItem(f"{pos['sl']:.5f}"))
            self.positions_table.setItem(row, 6, QTableWidgetItem(f"{pos['tp']:.5f}"))

            profit_item = QTableWidgetItem(f"{pos['profit']:.2f}")
            if pos['profit'] >= 0:
                profit_item.setForeground(QColor("green"))
            else:
                profit_item.setForeground(QColor("red"))
            self.positions_table.setItem(row, 7, profit_item)

    def closeEvent(self, event):
        """Handle window close event."""
        if self.worker:
            self.worker.stop()
        if self.trade_manager.is_connected:
            self.trade_manager.disconnect()
        event.accept()


if __name__ == '__main__':
    app = QApplication(sys.argv)
    ex = LyriaBotGUI()
    sys.exit(app.exec_())
