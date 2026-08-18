### FILE: lyria_bot/core/feedback_analyzer.py ###
import pandas as pd
import logging

from lyria_bot.ai.ensemble import beta_interval


class FeedbackAnalyzer:
    def __init__(self, log_file_path='trade_log.csv'):
        """Initializes the FeedbackAnalyzer.

        Args:
            log_file_path (str): Path to the trade log CSV file.
        """
        self.log_file_path = log_file_path
        self.trades_df = self._load_trades()

    def _load_trades(self):
        """Loads the trade log into a pandas DataFrame.

        Returns:
            pd.DataFrame: The loaded trade data.
        """
        try:
            self.trades_df = pd.read_csv(self.log_file_path)
            return self.trades_df
        except FileNotFoundError:
            logging.warning(f"Trade log file not found at {self.log_file_path}. No analysis can be performed.")
            return pd.DataFrame()

    def analyze_performance(self):
        """Calculates and returns key performance metrics from the trade log.

        Returns:
            dict: A dictionary of performance metrics.
        """
        if self.trades_df.empty:
            return {}

        # ensure pnl column is numeric
        self.trades_df['pnl'] = pd.to_numeric(self.trades_df['pnl'], errors='coerce')
        self.trades_df.dropna(subset=['pnl'], inplace=True)

        total_trades = len(self.trades_df)
        winning_trades = self.trades_df[self.trades_df['pnl'] > 0]
        losing_trades = self.trades_df[self.trades_df['pnl'] < 0]

        num_wins = len(winning_trades)
        num_losses = len(losing_trades)

        win_rate = (num_wins / total_trades) * 100 if total_trades > 0 else 0

        total_profit = winning_trades['pnl'].sum()
        total_loss = abs(losing_trades['pnl'].sum())

        profit_factor = total_profit / total_loss if total_loss > 0 else float('inf')

        average_win = total_profit / num_wins if num_wins > 0 else 0
        average_loss = total_loss / num_losses if num_losses > 0 else 0

        expectancy = (win_rate / 100 * average_win) - ((1 - win_rate / 100) * average_loss)
        interval_low, interval_high = beta_interval(num_wins, num_losses)

        metrics = {
            'total_trades': total_trades,
            'winning_trades': num_wins,
            'losing_trades': num_losses,
            'win_rate_pct': f"{win_rate:.2f}%",
            'total_profit': f"{total_profit:.2f}",
            'total_loss': f"{total_loss:.2f}",
            'profit_factor': f"{profit_factor:.2f}",
            'average_win': f"{average_win:.2f}",
            'average_loss': f"{average_loss:.2f}",
            'expectancy_per_trade': f"{expectancy:.2f}",
            'win_probability_95pct_interval': f"{interval_low:.1%}–{interval_high:.1%}"
        }

        logging.info(f"Performance Analysis: {' '.join(f'{key}: {value}' for key, value in metrics.items())}")
        return metrics


# Example usage:
if __name__ == '__main__':
    analyzer = FeedbackAnalyzer()
    performance_metrics = analyzer.analyze_performance()
    print("--- Trade Performance Analysis ---")
    for key, value in performance_metrics.items():
        print(f"{key.replace('_', ' ').title()}: {value}")
