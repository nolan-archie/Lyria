# LyriaBot — AI-Powered Forex Trading System

LyriaBot is a comprehensive, AI-driven algorithmic trading system for the
Forex market. It integrates a multi-model AI approach to analysis with a
PyQt5-based GUI, real-time control via Telegram, and robust risk
management and performance logging features.

## Architecture Diagram

```
                              User Interfaces
   +------------------+     +------------------+     +------------------+
   |   GUI (PyQt5)     |     |  Telegram Bot     |     |   Voice Alerts    |
   | (Control & Monitor)|     |(Signals & Cmds)  |     |  (Coqui TTS)      |
   +--------+---------+     +--------+---------+     +------------------+
            |                        |
            v                        v
            +------------------------+
            |     Trade Cycle Trigger      |
            |  Scheduler.py (APScheduler)  |
            +------------------------+
                        |
                        v
                +---------------+
                |  Core Engine   |
                | trade_manager.py |
                +---------------+
              [Connects to MT5] -> [Fetches Data] -> [Calls AI] -> [Executes Trades]
                        |
                        v
        +-------------------------------+
        |      ai/orchestrator.py         |
        |      (Analysis Request)         |
        +-------------------------------+
                        |
                        v
                 AI Analysis Layer
   +----------------+  +----------------+  +----------------+
   |market_structure |  | tech_reasoning |  | news_sentiment |
   |  (FVG, OB,       |  |(Trend, Patterns)|  |(Economic Events)|
   |  Liquidity)      |  +----------------+  +----------------+
   +----------------+           |                    |
                        v
                +----------------+
                |   verdict.py    |
                |(Aggregates &    |
                | Generates Verdict)|
                +----------------+
                        |
                        v
                Data & Feedback Loop
   +----------------+           +----------------+
   |trade_logger.py  | <-----> | feedback_analyzer|
   |  trade_log.csv  |           |(model_trainer.py)|
   +----------------+           +----------------+
```

## Features

- **Desktop GUI**: A PyQt5-based graphical user interface for real-time
  monitoring, manual control, and configuration.
- **Multi-Model AI Analysis**:
  - **Market Structure**: Identifies trendlines, patterns, and equal
    highs/lows via Fair Value Gaps, Order Blocks, and Liquidity Zones.
  - **Technical Analysis**: Detects fair market highs/lows using moving
    average crossovers and candlestick patterns.
  - **News Sentiment**: Analyzes mock economic news to gauge market
    sentiment for specific hours.
  - **LLM Verdict**: Aggregates all technical modules and uses a large
    language model via OpenRouter to generate a final trade decision, with
    a configurable risk percentage (e.g., 1%).
- **Risk Management**: A configurable Risk Management Engine calculates
  position size based on a configurable risk percentage.
- **Automated Trading Hours**: Uses APScheduler to restrict manual and
  automated trade signals and allows for manual trade overrides via
  Telegram.
- **Telegram Integration**: Sends trade signals, logs every trade, and
  its outcome to a CSV file for analysis and testing.
- **Feedback Loop**: Logs every trade and its outcome to a CSV file for
  performance analysis and simulated model fine-tuning.
- **Containerized**: Fully containerized with Docker for easy deployment
  and dependency management.
- **CI/CD Ready**: Includes a GitHub Actions workflow for automated
  linting and testing.

## Installation & Setup

### 1. Prerequisites

- [Docker](https://www.docker.com/get-started) and Docker Compose
- [MetaTrader 5](https://www.metatrader5.com/) installed and running on a
  Windows machine, or an accessible server.
- A Telegram Bot Token.

### 2. Configuration

1. **Clone the repository:**
   ```bash
   git clone <repository_url>
   cd lyria_bot
   ```

2. **Create the environment file:**
   Copy the example environment file and fill in your details.
   ```bash
   cp .env.example .env
   ```
   Edit the `.env` file:
   ```
   # --- API Keys ---
   # Get from https://openrouter.ai/keys
   OPENROUTER_API_KEY="your_openrouter_api_key"

   # --- Telegram Bot ---
   # Get from BotFather on Telegram
   TELEGRAM_BOT_TOKEN="your_telegram_bot_token"
   # Your personal Telegram chat ID to receive alerts and send commands
   TELEGRAM_CHAT_ID="your_telegram_chat_id"

   # --- MetaTrader 5 Credentials ---
   MT5_LOGIN=12345678
   MT5_PASSWORD="your_mt5_password"
   MT5_SERVER="YourBroker-Server"
   # Path to the MT5 terminal executable (if not in the default location)
   # Example for Windows: C:\Program Files\MetaTrader 5\terminal64.exe
   # Example for Linux (with Wine): /home/user/.wine/drive_c/Program Files/MetaTrader 5/terminal64.exe
   MT5_PATH=""
   ```

3. **Review Trading Configuration:**
   Open `config.ini` to adjust trading parameters like risk, reward
   ratio, and target symbols.

### 3. Running the Bot

#### Using Docker (Recommended)

Build and run the services using Docker Compose. This will start the
scheduler, which in turn runs the main trading logic.

```bash
docker-compose up --build
```

#### Local Development (for GUI)

To run the GUI, you will need a local Python environment. It's
recommended to run the containerized bot logic separately from the GUI.

1. **Create a virtual environment:**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows use `venv\Scripts\activate`
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Run the GUI:**
   ```bash
   python gui_main.py
   ```

## Usage

- **GUI**: Start the application to monitor account status, see live
  data, and manually control the bot:
  - You will receive trade signals automatically.
  - `BUY EURUSD 0.1` - Manually open a buy order.
  - `SELL GBPJPY 0.05` - Manually open a sell order.
  - `STATUS` - Get current account status and open positions.
  - `CLOSE EURUSD` - Close a specific position.
  - `CLOSE ALL` - Close all open positions.

## Testing

The project uses `pytest` for unit tests.

```bash
pytest
```

## CI/CD

The repository includes a GitHub Actions workflow in
`.github/workflows/main.yml`. It automatically runs `flake8` for linting
and `pytest` for tests on every push and pull request to the main
branch.

## Disclaimer

This software is a personal project built for learning purposes, covering
API orchestration, multi-model decision systems, and trading system
architecture. It is not financial advice, and trading Forex carries
substantial risk. Always test extensively on a demo account before
considering live deployment, and never risk capital you cannot afford to
lose.
# Lyria
