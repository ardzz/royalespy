import asyncio
import logging
from typing import Optional

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

from src.domain.entities import Match, MatchResult
from src.application.services import MatchService, AnalysisService
from src.application.use_cases import PollMatchesUseCase
from .handlers import CommandHandlers

logger = logging.getLogger(__name__)


class TelegramBot:
    def __init__(
        self,
        token: str,
        match_service: MatchService,
        analysis_service: AnalysisService,
        player_tag: str,
        poll_interval: int = 5,
        whitelist_chat_ids: list[int] = None,
    ):
        self._token = token
        self._match_service = match_service
        self._analysis_service = analysis_service
        self._player_tag = player_tag
        self._poll_interval = poll_interval
        self._whitelist = whitelist_chat_ids or []
        self._application: Optional[Application] = None
        self._poll_use_case: Optional[PollMatchesUseCase] = None
        self._poll_task: Optional[asyncio.Task] = None
        self._chat_ids: set[int] = set()  # Subscribed chat IDs
        self._running = False

    async def start(self) -> None:
        """Initialize and start the bot."""
        # Build application
        self._application = (
            Application.builder()
            .token(self._token)
            .build()
        )

        # Auto-subscribe whitelisted chats
        for chat_id in self._whitelist:
            self._chat_ids.add(chat_id)
            logger.info(f"Auto-subscribed whitelisted chat {chat_id}")

        # Setup handlers
        handlers = CommandHandlers(
            match_service=self._match_service,
            analysis_service=self._analysis_service,
            player_tag=self._player_tag,
            subscribe_callback=self._subscribe_chat,
            unsubscribe_callback=self._unsubscribe_chat,
            whitelist_chat_ids=self._whitelist,
        )

        # Basic commands
        self._application.add_handler(CommandHandler("start", handlers.start))
        self._application.add_handler(CommandHandler("help", handlers.help))
        self._application.add_handler(CommandHandler("stats", handlers.stats))
        self._application.add_handler(CommandHandler("recent", handlers.recent))
        self._application.add_handler(CommandHandler("profile", handlers.profile))
        self._application.add_handler(CommandHandler("subscribe", handlers.subscribe))
        self._application.add_handler(CommandHandler("unsubscribe", handlers.unsubscribe))

        # Analytics commands
        self._application.add_handler(CommandHandler("winrate", handlers.winrate))
        self._application.add_handler(CommandHandler("types", handlers.types))
        self._application.add_handler(CommandHandler("heatmap", handlers.heatmap))
        self._application.add_handler(CommandHandler("dashboard", handlers.dashboard))
        self._application.add_handler(CommandHandler("streaks", handlers.streaks))

        # Setup polling use case
        self._poll_use_case = PollMatchesUseCase(
            match_service=self._match_service,
            player_tag=self._player_tag,
            poll_interval=self._poll_interval,
        )
        self._poll_use_case.set_callback(self._on_new_match)

        # Start bot
        logger.info("Starting Telegram bot...")
        await self._application.initialize()
        await self._application.start()
        await self._application.updater.start_polling()

        self._running = True

        # Start match polling in background
        self._poll_task = asyncio.create_task(self._poll_use_case.start())

    async def stop(self) -> None:
        """Stop the bot."""
        self._running = False

        # Stop match polling
        if self._poll_use_case:
            self._poll_use_case.stop()

        if self._poll_task and not self._poll_task.done():
            self._poll_task.cancel()
            try:
                await self._poll_task
            except asyncio.CancelledError:
                pass

        # Stop telegram bot
        if self._application:
            if self._application.updater.running:
                await self._application.updater.stop()
            await self._application.stop()
            await self._application.shutdown()

    async def _on_new_match(self, match: Match) -> None:
        """Handle new match notification."""
        if not self._chat_ids or not self._application:
            return

        # Skip old matches (older than 2 minutes) - happens when creating new database
        from datetime import datetime, timedelta
        if datetime.now() - match.timestamp > timedelta(minutes=2):
            logger.debug(f"Skipping notification for old match: {match.id}")
            return

        # Build notification message
        result = match.get_result_for_player(self._player_tag)
        player = match.get_player(self._player_tag)

        emoji = "🏆" if result == MatchResult.WIN else "❌" if result == MatchResult.LOSS else "🤝"
        result_text = result.value.upper()

        # Calculate crowns
        crowns_text = ""
        if player:
            if match.is_2v2:
                # In 2v2, stars is already team's crown count
                my_crowns = player.crowns or 0
                enemy_crowns = 0
                for p in match.players:
                    if p.winner != player.winner:
                        enemy_crowns = p.crowns or 0
                        break
                crowns_text = f" ({my_crowns}-{enemy_crowns})"
            else:
                opponent_crowns = 0
                for p in match.players:
                    if p.tag.upper() != self._player_tag.upper():
                        opponent_crowns = p.crowns or 0
                        break
                crowns_text = f" ({player.crowns or 0}-{opponent_crowns})"

        message = (
            f"{emoji} <b>New Match Result</b>\n\n"
            f"<b>Result:</b> {result_text}{crowns_text}\n"
            f"<b>Type:</b> {match.display_name}\n"
            f"<b>Time:</b> {match.timestamp.strftime('%Y-%m-%d %H:%M')}\n"
        )

        if match.arena:
            message += f"<b>Arena:</b> {match.arena}\n"

        # Send to all subscribed chats
        for chat_id in self._chat_ids.copy():
            try:
                await self._application.bot.send_message(
                    chat_id=chat_id,
                    text=message,
                    parse_mode="HTML",
                )
            except Exception as e:
                logger.error(f"Failed to send to {chat_id}: {e}")
                self._chat_ids.discard(chat_id)

    def _subscribe_chat(self, chat_id: int) -> bool:
        """Subscribe a chat to notifications."""
        if chat_id in self._chat_ids:
            return False
        self._chat_ids.add(chat_id)
        logger.info(f"Chat {chat_id} subscribed to notifications")
        return True

    def _unsubscribe_chat(self, chat_id: int) -> bool:
        """Unsubscribe a chat from notifications."""
        if chat_id not in self._chat_ids:
            return False
        self._chat_ids.discard(chat_id)
        logger.info(f"Chat {chat_id} unsubscribed from notifications")
        return True
