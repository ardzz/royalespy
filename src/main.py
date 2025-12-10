import asyncio
import logging
import sys

from src.config import Settings
from src.infrastructure.database import Database, SQLiteMatchRepository
from src.infrastructure.external import StatsRoyaleClient
from src.application.services import MatchService, AnalysisService
from src.presentation import TelegramBot

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)

# Suppress httpx logs (they expose bot token in URLs)
logging.getLogger("httpx").setLevel(logging.WARNING)


async def main() -> None:
    """Main entry point."""
    # Load settings
    settings = Settings.from_env()

    if not settings.telegram_bot_token or settings.telegram_bot_token == "your_telegram_bot_token_here":
        logger.error("TELEGRAM_BOT_TOKEN not configured!")
        sys.exit(1)

    if not settings.player_tag:
        logger.error("PLAYER_TAG not configured!")
        sys.exit(1)

    logger.info(f"Starting Clash Royale Stats Bot...")
    logger.info(f"Player Tag: #{settings.player_tag}")
    logger.info(f"Poll Interval: {settings.poll_interval}s")
    logger.info(f"Database: {settings.database_path}")
    if settings.whitelist_chat_ids:
        logger.info(f"Whitelist: {settings.whitelist_chat_ids}")

    # Initialize database
    database = Database(settings.database_path)
    await database.connect()
    logger.info("Database connected")

    # Initialize repository and services
    repository = SQLiteMatchRepository(database)
    api_client = StatsRoyaleClient()
    match_service = MatchService(repository, api_client)
    analysis_service = AnalysisService(repository)

    # Initialize and start bot
    bot = TelegramBot(
        token=settings.telegram_bot_token,
        match_service=match_service,
        analysis_service=analysis_service,
        player_tag=settings.player_tag,
        poll_interval=settings.poll_interval,
        whitelist_chat_ids=settings.whitelist_chat_ids,
    )

    try:
        await bot.start()
        logger.info("Bot started successfully! Press Ctrl+C to stop.")

        # Keep running forever until interrupted
        while True:
            await asyncio.sleep(1)

    except (KeyboardInterrupt, asyncio.CancelledError):
        pass  # Normal shutdown
    except Exception as e:
        logger.error(f"Error: {e}")
    finally:
        logger.info("Shutting down...")
        try:
            await bot.stop()
        except Exception as e:
            logger.debug(f"Bot stop error (ignored): {e}")
        try:
            await database.disconnect()
        except Exception as e:
            logger.debug(f"Database disconnect error (ignored): {e}")
        logger.info("Shutdown complete")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass  # Clean exit
