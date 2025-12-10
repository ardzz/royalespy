import asyncio
import logging
from typing import Callable, Optional

from src.domain.entities import Match
from src.application.services import MatchService

logger = logging.getLogger(__name__)


class PollMatchesUseCase:
    """
    Use case for continuously polling matches from the API.
    Notifies via callback when new matches are found.
    """

    def __init__(
        self,
        match_service: MatchService,
        player_tag: str,
        poll_interval: int = 5,
    ):
        self._match_service = match_service
        self._player_tag = player_tag
        self._poll_interval = poll_interval
        self._running = False
        self._on_new_match: Optional[Callable[[Match], None]] = None

    def set_callback(self, callback: Callable[[Match], None]) -> None:
        """Set callback for new match notifications."""
        self._on_new_match = callback

    async def start(self) -> None:
        """Start polling loop."""
        self._running = True
        logger.info(
            f"Starting match polling for {self._player_tag} "
            f"(interval: {self._poll_interval}s)"
        )

        while self._running:
            try:
                new_matches = await self._match_service.sync_matches(self._player_tag)

                # Notify about new matches
                if new_matches and self._on_new_match:
                    for match in new_matches:
                        try:
                            await self._notify(match)
                        except Exception as e:
                            logger.error(f"Callback error: {e}")

            except Exception as e:
                logger.error(f"Polling error: {e}")

            await asyncio.sleep(self._poll_interval)

    def stop(self) -> None:
        """Stop polling loop."""
        self._running = False
        logger.info("Stopping match polling")

    async def _notify(self, match: Match) -> None:
        """Notify callback about new match."""
        if self._on_new_match:
            if asyncio.iscoroutinefunction(self._on_new_match):
                await self._on_new_match(match)
            else:
                self._on_new_match(match)
