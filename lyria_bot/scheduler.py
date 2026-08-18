### FILE: lyria_bot/scheduler.py ###
import logging
import configparser
import time

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
import pytz

from lyria_bot.core.trade_manager import TradeManager
from lyria_bot.core.feedback_analyzer import FeedbackAnalyzer
from lyria_bot.core.model_trainer import ModelTrainer
from lyria_bot.core.audit_store import AuditStore
from lyria_bot.telegram_bot import TelegramBot

# Setup basic logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')


def main_job(trade_manager: TradeManager):
    """The main job to be scheduled."""
    logging.info("--- The main job triggered ---")
    try:
        if not trade_manager.is_connected:
            if not trade_manager.connect():
                logging.error("Could not connect to MT5. Aborting job.")
                return
        trade_manager.run_trade_cycle()
    except Exception as e:
        logging.error(f"An error occurred in the main job: {e}", exc_info=True)
    finally:
        # disconnect after the job is done to free resources
        if trade_manager.is_connected:
            trade_manager.disconnect()


def feedback_job():
    """A daily job to analyze performance and retrain models."""
    logging.info("--- Scheduler triggered daily feedback job. ---")
    try:
        analyzer = FeedbackAnalyzer()
        analyzer.analyze_performance()

        trainer = ModelTrainer()
        trainer.simulate_fine_tuning()
        features = AuditStore().analysis_feature_history()
        numeric_features = [column for column in features.columns if column not in {"recorded_at", "regime"}]
        if len(features) >= 40:
            midpoint = len(features) // 2
            drift_state = trainer.assess_feature_drift(features.iloc[:midpoint], features.iloc[midpoint:], numeric_features)
            logging.info("Feature drift assessment: retrain_required=%s", drift_state["retrain_required"])
        else:
            logging.info("Not enough audited feature snapshots for drift assessment.")
    except Exception as e:
        logging.error(f"An error occurred in the feedback job: {e}", exc_info=True)


if __name__ == '__main__':
    config = configparser.ConfigParser()
    config.read('config.ini')

    # Initialize Telegram Bot if enabled
    telegram_bot = None
    if config['telegram'].getboolean('enabled'):
        try:
            telegram_bot = TelegramBot()
            telegram_bot.start()
            logging.info("Telegram Bot started.")
        except Exception as e:
            logging.error(f"Failed to start Telegram Bot: {e}")

    # Pass the sender method to the TradeManager, if a telegram bot is active,
    # so that it can send messages via it for command handling
    sender_func = telegram_bot.send_message if telegram_bot else None
    tm = TradeManager(telegram_sender=sender_func)

    # If a telegram bot is active, pass the trade manager to it for command handling
    if telegram_bot:
        telegram_bot.set_trade_manager(tm)

    # Initialize the scheduler
    scheduler = BlockingScheduler(timezone=pytz.timezone(config['scheduler']['timezone']))

    # Schedule the main trading job
    main_trigger = CronTrigger(
        day_of_week=config['scheduler']['trade_days'],
        hour=config['scheduler']['start_hour'],
        minute=0,
        second=5  # Start a few seconds past the hour
    )
    scheduler.add_job(
        main_job,
        trigger=main_trigger,
        id='main_trading_job',
        name='Run the main trading logic',
        replace_existing=True,
        args=[tm]
    )

    # A simple trigger to run every 15 minutes within the trading window
    # This is more realistic for an intraday bot
    schedule_hour = f"{config['scheduler']['start_hour']}-{int(config['scheduler']['end_hour']) - 1}"
    main_job_trigger_15 = CronTrigger(
        minute='*/15',  # Every 15 minutes
        hour=schedule_hour,
        day_of_week=config['scheduler']['trade_days'],
    )
    scheduler.add_job(
        main_job,
        trigger=main_job_trigger_15,
        id='main_trading_job_15',
        name='Run the main trading logic every 15 mins',
        replace_existing=True,
        args=[tm]
    )

    # Schedule the feedback job to run once per day outside of trading hours
    scheduler.add_job(
        feedback_job,
        trigger='cron',
        day_of_week='mon-fri',
        hour=20,  # 8 PM
        minute=0,
        id='daily_feedback_job',
        name='Run daily performance analysis and model tuning',
        replace_existing=True
    )

    logging.info("Scheduler started. Press Ctrl+C to exit.")
    logging.info(f"Scheduled jobs: {scheduler.print_jobs()}")

    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        if telegram_bot:
            telegram_bot.stop()
        scheduler.shutdown()
        logging.info("Scheduler shut down.")
