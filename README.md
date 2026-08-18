# LyriaBot — AI-Assisted Forex Trading System

> Status: v2 foundation. Designed for demo/paper trading first; live execution
> remains opt-in and must be independently validated with your broker.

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

## v2 capabilities

The project now has a production-oriented decision core. It adds more than 25
concrete capabilities to the original prototype:

- Provider-neutral AI routing: OpenRouter, OpenAI, Anthropic, Google Gemini,
  Ollama, and any OpenAI-compatible gateway.
- Vision-ready chart input, JSON-constrained model responses, model usage
  capture, timeouts, and graceful deterministic fallback.
- An evidence-first decision pipeline where a model can veto—not reverse—a
  deterministic signal.
- OHLC schema validation, chronological sorting, missing-data rejection, and
  impossible-candle detection.
- EMA(9/21), SMA(50), trend confluence, one- and five-bar returns, RSI(14),
  ATR(14), ATR%, Bollinger bands, band position, candle-body quality, range,
  volume ratio, volatility-regime detection, and feature snapshots.
- Fair-value gaps, order blocks, liquidity zones, trend/crossover/engulfing
  analysis, score-based ensemble verdicts, and calibrated confidence.
- Portfolio position limits, per-symbol limits, daily-loss circuit breaker,
  spread filter, signal confidence floor, cooldowns, and a kill switch.
- Broker-aware tick-value/tick-size sizing, minimum/maximum volume bounds,
  volume-step rounding, zero-risk rejection, and precision-safe math.
- SQLite append-only audit events for analyses, blocks, order submission, and
  opened orders; existing CSV export remains available.
- Walk-forward backtesting without look-ahead bias, R-multiple results,
  equity curves, win rate, and maximum drawdown.
- Regression tests for features, provider payloads, risk sizing, and
  guardrails.

## Institutional-data and execution layer

The second v2 layer introduces the contracts needed to connect licensed,
real-time feeds without entangling trading logic with a particular vendor:

- L2/L3-style order-book snapshots with spread and imbalance calculations.
- Dated news items with exponential sentiment decay, instead of random mock
  sentiment determining a decision.
- Cross-asset price contract for bonds, volatility products, sectors, or other
  leading indicators.
- Explainable online regime classification (trend, volatility, and return
  autocorrelation) and Population Stability Index feature-drift reports.
- Fractional Kelly, volatility-target sizing, correlation-aware historical VaR
  and expected-shortfall portfolio estimates.
- Model-agnostic weighted ensembles that explicitly abstain on disagreement,
  plus beta-binomial confidence intervals for strategy win-rate uncertainty.
- Spread, slippage, participation-impact, latency tracking, and delayed-entry
  settings in walk-forward simulations.
- Concurrent shadow mode, which records hypothetical decisions while
  `shadow_only` blocks all live order submission.

Data adapters do not include unlicensed scraping or fake institutional feeds.
Connect a licensed provider by implementing `MarketDataSource` in
`lyria_bot/data/ingestion.py`; this preserves testability and data provenance.

Each audit event now includes the regime and its confidence, AI provider/model,
and prompt version. This makes a decision reproducible after strategy or prompt
changes. On Linux, MT5 is intentionally an optional dependency so CI can run in
mock mode; deploy the MT5 bridge on a Windows host.

“Every AI” is not a literal or stable target—new APIs appear constantly. The
`compatible` adapter is the durable solution: point it at any provider that
implements the OpenAI chat-completions format, without changing application
code.

## Original features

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
   # AI provider configuration (OpenRouter, OpenAI, Anthropic, Google,
   # Ollama, or compatible). See .env.example for all options.
   LYRIA_AI_PROVIDER=openrouter
   LYRIA_AI_MODEL=openai/gpt-4o-mini
   LYRIA_AI_API_KEY="your_provider_api_key"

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

Run a walk-forward check from your own OHLC data before enabling any strategy.
Backtest results are diagnostic only; they are not evidence of future returns.

## Safety controls

`[risk]` in `config.ini` is evaluated immediately before every order. Set
`kill_switch = true` to block new automated orders while leaving monitoring and
audit logging online. AI analysis never bypasses these controls.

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
