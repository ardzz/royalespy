import logging
from typing import Callable, Optional

from telegram import Update
from telegram.ext import ContextTypes

from src.domain.entities import MatchResult
from src.application.services import MatchService, AnalysisService

logger = logging.getLogger(__name__)


class CommandHandlers:
    def __init__(
        self,
        match_service: MatchService,
        analysis_service: AnalysisService,
        player_tag: str,
        subscribe_callback: Callable[[int], bool],
        unsubscribe_callback: Callable[[int], bool],
        whitelist_chat_ids: list[int] = None,
    ):
        self._match_service = match_service
        self._analysis_service = analysis_service
        self._player_tag = player_tag
        self._subscribe = subscribe_callback
        self._unsubscribe = unsubscribe_callback
        self._whitelist = set(whitelist_chat_ids) if whitelist_chat_ids else set()

    def _is_allowed(self, chat_id: int) -> bool:
        """Check if chat is allowed (empty whitelist = allow all)."""
        if not self._whitelist:
            return True
        return chat_id in self._whitelist

    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handle /start command."""
        if not self._is_allowed(update.effective_chat.id):
            logger.warning(f"Unauthorized access attempt from chat {update.effective_chat.id}")
            return
        message = (
            "🏰 <b>Clash Royale Stats Bot</b>\n\n"
            f"Tracking player: <code>#{self._player_tag}</code>\n\n"
            "<b>📋 Basic Commands:</b>\n"
            "/profile - View player profile\n"
            "/stats - View match statistics\n"
            "/recent - View recent matches\n\n"
            "<b>📊 Analytics (Charts):</b>\n"
            "/winrate - Win rate over time chart\n"
            "/types - Performance by match type\n"
            "/heatmap - Activity & performance heatmap\n"
            "/dashboard - Full analytics dashboard\n"
            "/streaks - Win/loss streak analysis\n\n"
            "<b>🔔 Notifications:</b>\n"
            "/subscribe - Get notified of new matches\n"
            "/unsubscribe - Stop notifications\n\n"
            "/help - Show this help message"
        )
        await update.message.reply_text(message, parse_mode="HTML")

    async def help(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handle /help command."""
        await self.start(update, context)

    async def profile(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handle /profile command."""
        if not self._is_allowed(update.effective_chat.id):
            return
        player = await self._match_service.get_player(self._player_tag)

        if not player:
            await update.message.reply_text("❌ Failed to fetch player profile.")
            return

        message = (
            f"👤 <b>{player.name}</b>\n"
            f"🏷️ <code>#{player.tag}</code>\n\n"
            f"🏆 <b>Trophies:</b> {player.trophies:,}\n"
            f"📈 <b>Max Trophies:</b> {player.max_trophies:,}\n"
            f"👑 <b>Level:</b> {player.king_level}\n"
        )

        if player.clan_name:
            message += f"🛡️ <b>Clan:</b> {player.clan_name}\n"

        message += (
            f"\n📊 <b>Lifetime Stats:</b>\n"
            f"  • Games: {player.total_games:,}\n"
            f"  • Wins: {player.wins:,}\n"
            f"  • Losses: {player.losses:,}\n"
            f"  • Win Rate: {player.win_rate:.1f}%\n"
            f"  • 3-Crown Wins: {player.three_crown_wins:,}\n"
            f"\n🃏 <b>Cards Found:</b> {player.cards_found}\n"
            f"💝 <b>Donations:</b> {player.donations:,}\n"
            f"⚔️ <b>War Day Wins:</b> {player.war_day_wins:,}"
        )

        await update.message.reply_text(message, parse_mode="HTML")

    async def stats(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handle /stats command."""
        if not self._is_allowed(update.effective_chat.id):
            return
        stats = await self._match_service.get_stats(self._player_tag)
        total = await self._match_service.get_total_matches(self._player_tag)

        if total == 0:
            await update.message.reply_text(
                "📊 No matches recorded yet.\n"
                "Matches will be collected automatically."
            )
            return

        message = (
            f"📊 <b>Match Statistics</b>\n"
            f"Player: <code>#{self._player_tag}</code>\n\n"
            f"<b>Total Tracked:</b> {stats['total']:,} matches\n"
            f"<b>Wins:</b> {stats['wins']:,}\n"
            f"<b>Losses:</b> {stats['losses']:,}\n"
            f"<b>Draws:</b> {stats['draws']:,}\n"
            f"<b>Win Rate:</b> {stats['win_rate']:.1f}%\n"
        )

        # Stats by type
        by_type = stats.get("by_type", {})
        if by_type:
            message += "\n<b>By Match Type:</b>\n"
            for match_type, type_stats in by_type.items():
                message += (
                    f"  • {match_type}: "
                    f"{type_stats['wins']}W-{type_stats['losses']}L "
                    f"({type_stats['win_rate']:.1f}%)\n"
                )

        await update.message.reply_text(message, parse_mode="HTML")

    async def recent(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handle /recent command."""
        if not self._is_allowed(update.effective_chat.id):
            return
        matches = await self._match_service.get_matches(
            player_tag=self._player_tag,
            limit=10,
        )

        if not matches:
            await update.message.reply_text(
                "📋 No recent matches recorded.\n"
                "Matches will be collected automatically."
            )
            return

        message = f"📋 <b>Recent Matches</b>\n\n"

        for i, match in enumerate(matches, 1):
            result = match.get_result_for_player(self._player_tag)
            player = match.get_player(self._player_tag)

            emoji = "🏆" if result == MatchResult.WIN else "❌" if result == MatchResult.LOSS else "🤝"

            # Calculate crowns
            crowns_text = ""
            if player:
                tag_upper = self._player_tag.upper().lstrip("#")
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
                    # 1v1 match
                    opponent_crowns = 0
                    for p in match.players:
                        if p.tag.upper().lstrip("#") != tag_upper:
                            opponent_crowns = p.crowns or 0
                            break
                    crowns_text = f" ({player.crowns or 0}-{opponent_crowns})"

            time_str = match.timestamp.strftime("%m/%d %H:%M")
            message += f"{emoji} <b>{match.display_name}</b>{crowns_text} - {time_str}\n"

        await update.message.reply_text(message, parse_mode="HTML")

    async def subscribe(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handle /subscribe command."""
        chat_id = update.effective_chat.id
        if not self._is_allowed(chat_id):
            return

        if self._subscribe(chat_id):
            await update.message.reply_text(
                "✅ Subscribed! You will receive notifications for new matches."
            )
        else:
            await update.message.reply_text(
                "ℹ️ You are already subscribed to notifications."
            )

    async def unsubscribe(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handle /unsubscribe command."""
        chat_id = update.effective_chat.id
        if not self._is_allowed(chat_id):
            return

        if self._unsubscribe(chat_id):
            await update.message.reply_text(
                "✅ Unsubscribed. You will no longer receive notifications."
            )
        else:
            await update.message.reply_text(
                "ℹ️ You are not subscribed to notifications."
            )

    # ==================== ANALYSIS COMMANDS ====================

    async def winrate(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handle /winrate command - Generate win rate chart."""
        if not self._is_allowed(update.effective_chat.id):
            return
        await update.message.reply_text("📊 Generating win rate analysis...")

        try:
            chart = await self._analysis_service.generate_win_rate_chart(
                self._player_tag, days=30
            )

            if chart:
                await update.message.reply_photo(
                    photo=chart,
                    caption="📈 <b>Win Rate Analysis</b>\nShowing cumulative and rolling win rate over the last 30 days.",
                    parse_mode="HTML"
                )
            else:
                await update.message.reply_text(
                    "❌ Not enough data to generate chart.\n"
                    "Need at least 2 matches recorded."
                )
        except Exception as e:
            logger.error(f"Failed to generate winrate chart: {e}")
            await update.message.reply_text("❌ Failed to generate chart.")

    async def types(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handle /types command - Generate match type performance chart."""
        if not self._is_allowed(update.effective_chat.id):
            return
        await update.message.reply_text("📊 Generating match type analysis...")

        try:
            chart = await self._analysis_service.generate_match_type_chart(
                self._player_tag
            )

            if chart:
                await update.message.reply_photo(
                    photo=chart,
                    caption="📊 <b>Performance by Match Type</b>\nWin/Loss distribution and win rates across different game modes.",
                    parse_mode="HTML"
                )
            else:
                await update.message.reply_text(
                    "❌ Not enough data to generate chart.\n"
                    "Need matches recorded first."
                )
        except Exception as e:
            logger.error(f"Failed to generate types chart: {e}")
            await update.message.reply_text("❌ Failed to generate chart.")

    async def heatmap(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handle /heatmap command - Generate activity heatmap."""
        if not self._is_allowed(update.effective_chat.id):
            return
        await update.message.reply_text("📊 Generating activity heatmap...")

        try:
            chart = await self._analysis_service.generate_hourly_heatmap(
                self._player_tag, days=30
            )

            if chart:
                await update.message.reply_photo(
                    photo=chart,
                    caption="🗓️ <b>Activity & Performance Heatmap</b>\nShowing when you play and your performance patterns by hour and day.",
                    parse_mode="HTML"
                )
            else:
                await update.message.reply_text(
                    "❌ Not enough data to generate heatmap.\n"
                    "Need at least 5 matches recorded."
                )
        except Exception as e:
            logger.error(f"Failed to generate heatmap: {e}")
            await update.message.reply_text("❌ Failed to generate chart.")

    async def dashboard(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handle /dashboard command - Generate full analytics dashboard."""
        if not self._is_allowed(update.effective_chat.id):
            return
        await update.message.reply_text("📊 Generating comprehensive dashboard... This may take a moment.")

        try:
            chart = await self._analysis_service.generate_performance_summary(
                self._player_tag
            )

            if chart:
                await update.message.reply_photo(
                    photo=chart,
                    caption="🎯 <b>Performance Analytics Dashboard</b>\nComprehensive statistical analysis of your gameplay.",
                    parse_mode="HTML"
                )
            else:
                await update.message.reply_text(
                    "❌ Not enough data to generate dashboard.\n"
                    "Need at least 5 matches recorded."
                )
        except Exception as e:
            logger.error(f"Failed to generate dashboard: {e}")
            await update.message.reply_text("❌ Failed to generate chart.")

    async def streaks(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handle /streaks command - Generate streak analysis."""
        if not self._is_allowed(update.effective_chat.id):
            return
        await update.message.reply_text("📊 Analyzing win/loss streaks...")

        try:
            chart = await self._analysis_service.generate_streak_analysis(
                self._player_tag
            )

            if chart:
                await update.message.reply_photo(
                    photo=chart,
                    caption="🔥 <b>Streak Analysis</b>\nWin and loss streak patterns in your match history.",
                    parse_mode="HTML"
                )
            else:
                await update.message.reply_text(
                    "❌ Not enough data to analyze streaks.\n"
                    "Need at least 10 matches recorded."
                )
        except Exception as e:
            logger.error(f"Failed to generate streaks chart: {e}")
            await update.message.reply_text("❌ Failed to generate chart.")
