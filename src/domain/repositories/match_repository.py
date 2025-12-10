from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional
from ..entities import Match


class MatchRepository(ABC):
    """Abstract repository for match persistence."""

    @abstractmethod
    async def save(self, match: Match) -> None:
        """Save a match to the repository."""
        pass

    @abstractmethod
    async def get_by_id(self, match_id: str) -> Optional[Match]:
        """Get a match by its ID."""
        pass

    @abstractmethod
    async def exists(self, match_id: str) -> bool:
        """Check if a match exists."""
        pass

    @abstractmethod
    async def get_all(
        self,
        player_tag: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Match]:
        """Get all matches with optional filtering."""
        pass

    @abstractmethod
    async def get_matches_since(
        self,
        since: datetime,
        player_tag: Optional[str] = None,
    ) -> list[Match]:
        """Get matches since a specific datetime."""
        pass

    @abstractmethod
    async def count(self, player_tag: Optional[str] = None) -> int:
        """Count total matches."""
        pass

    @abstractmethod
    async def get_stats(self, player_tag: str) -> dict:
        """Get aggregated stats for a player."""
        pass
