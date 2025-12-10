import logging
from datetime import datetime, timedelta
from typing import Optional

from src.domain.entities import Match, Player
from src.domain.repositories import MatchRepository
from src.infrastructure.external import StatsRoyaleClient

logger = logging.getLogger(__name__)


class MatchService:
    def __init__(
        self,
        repository: MatchRepository,
        api_client: StatsRoyaleClient,
    ):
        self._repository = repository
        self._api_client = api_client

    async def get_player(self, player_tag: str) -> Optional[Player]:
        """Get player profile."""
        return self._api_client.get_player(player_tag)

    async def sync_matches(self, player_tag: str) -> list[Match]:
        """
        Sync matches from API to database.
        Returns list of new matches that were added.
        """
        # Fetch matches from API
        api_matches = self._api_client.get_matches(player_tag)

        if not api_matches:
            logger.debug(f"No matches found for {player_tag}")
            return []

        new_matches = []
        for match in api_matches:
            # Check if match already exists
            if not await self._repository.exists(match.id):
                await self._repository.save(match)
                new_matches.append(match)
                logger.info(f"Saved new match: {match.id} ({match.type})")

        if new_matches:
            logger.info(f"Synced {len(new_matches)} new matches for {player_tag}")

        return new_matches

    async def get_matches(
        self,
        player_tag: str,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Match]:
        """Get matches from database."""
        return await self._repository.get_all(
            player_tag=player_tag,
            limit=limit,
            offset=offset,
        )

    async def get_recent_matches(
        self,
        player_tag: str,
        hours: int = 24,
    ) -> list[Match]:
        """Get matches from the last N hours."""
        since = datetime.now() - timedelta(hours=hours)
        return await self._repository.get_matches_since(since, player_tag)

    async def get_stats(self, player_tag: str) -> dict:
        """Get aggregated stats for player."""
        return await self._repository.get_stats(player_tag)

    async def get_total_matches(self, player_tag: str) -> int:
        """Get total match count."""
        return await self._repository.count(player_tag)
