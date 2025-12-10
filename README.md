# Clash Royale Telegram Bot

A Telegram bot that tracks Clash Royale matches and provides statistical analysis with scientific visualizations.

## Features

- **Real-time Match Tracking**: Polls Stats Royale API every 5 seconds for new matches
- **Match History Storage**: SQLite database for historical match data
- **2v2 Support**: Full support for Path of Legends 2v2 matches with correct crown display
- **Statistical Analysis**: Matplotlib/Seaborn charts with dark theme
  - Win rate trends (cumulative & rolling)
  - Performance by match type
  - Activity heatmaps by hour/day
  - Performance dashboard with gauges and confidence intervals
  - Win/loss streak analysis
- **Chat Whitelist**: Restrict bot access to specific Telegram chat IDs
- **Auto-subscribe**: Whitelisted chats automatically receive match notifications
- **Docker Support**: Easy deployment with docker-compose

## Commands

| Command | Description |
|---------|-------------|
| `/start` | Show help menu |
| `/help` | Show help menu |
| `/profile` | View player profile from API |
| `/stats` | View aggregated match statistics |
| `/recent` | View last 10 matches |
| `/subscribe` | Subscribe to match notifications |
| `/unsubscribe` | Unsubscribe from notifications |
| `/winrate` | Win rate chart over time |
| `/types` | Performance by match type chart |
| `/heatmap` | Activity & win rate heatmap |
| `/dashboard` | Full analytics dashboard |
| `/streaks` | Win/loss streak analysis |

## Installation

### Prerequisites

- Python 3.12+
- Telegram Bot Token (from [@BotFather](https://t.me/BotFather))

### Local Setup

1. Clone the repository:
```bash
git clone <repository-url>
cd clashroyale
```

2. Create virtual environment:
```bash
python -m venv .venv
.venv\Scripts\activate  # Windows
source .venv/bin/activate  # Linux/Mac
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Configure environment:
```bash
cp .env.example .env
# Edit .env with your settings
```

5. Run the bot:
```bash
python -m src.main
```

### Docker Setup

1. Configure environment:
```bash
cp .env.example .env
# Edit .env with your settings
```

2. Run with docker-compose:
```bash
docker compose up --build
```

## Configuration

Edit `.env` file:

```env
TELEGRAM_BOT_TOKEN=your_bot_token_here
PLAYER_TAG=8UJCR8VJ
POLL_INTERVAL=5
DATABASE_PATH=./data/clashroyale.db
WHITELIST_CHAT_IDS=123456789,987654321
```

| Variable | Description |
|----------|-------------|
| `TELEGRAM_BOT_TOKEN` | Telegram bot token from BotFather |
| `PLAYER_TAG` | Clash Royale player tag (without #) |
| `POLL_INTERVAL` | API polling interval in seconds |
| `DATABASE_PATH` | SQLite database file path |
| `WHITELIST_CHAT_IDS` | Comma-separated chat IDs (empty = allow all) |

## Project Structure

```
src/
├── config/              # Settings and configuration
├── domain/              # Business entities and interfaces
│   ├── entities/        # Match, Player, Card dataclasses
│   └── repositories/    # Repository interfaces
├── infrastructure/      # External implementations
│   ├── database/        # SQLite connection and repository
│   └── external/        # Stats Royale API client
├── application/         # Business logic
│   ├── services/        # MatchService, AnalysisService
│   └── use_cases/       # PollMatchesUseCase
├── presentation/        # User interface
│   └── telegram/        # Bot and command handlers
└── main.py              # Entry point
```

## API

This bot uses the Stats Royale API which provides:
- Player profile data
- Match history (last ~37 matches)
- Card statistics
- Lifetime stats

No API key required.

## License

MIT
