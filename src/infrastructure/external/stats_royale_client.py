import logging
from datetime import datetime
from typing import Optional
import requests

from src.domain.entities import Match, MatchPlayer, Player, Card

logger = logging.getLogger(__name__)


class StatsRoyaleClient:
    BASE_URL = "https://stats-royale-api-js-beta-z2msk5bu3q-uk.a.run.app"

    def __init__(self, timeout: int = 30):
        self._timeout = timeout
        self._session = requests.Session()

    def get_profile(self, player_tag: str) -> Optional[dict]:
        """Fetch full profile data from Stats Royale API."""
        tag = player_tag.lstrip("#")
        url = f"{self.BASE_URL}/profile/{tag}"

        try:
            response = self._session.get(url, timeout=self._timeout)
            response.raise_for_status()
            data = response.json()

            if data.get("success"):
                return data
            return None
        except requests.RequestException as e:
            logger.error(f"Failed to fetch profile for {player_tag}: {e}")
            return None

    def get_matches(self, player_tag: str) -> list[Match]:
        """Fetch and parse matches for a player."""
        data = self.get_profile(player_tag)
        if not data:
            return []

        raw_matches = data.get("matches", [])
        matches = []

        for raw in raw_matches:
            try:
                match = self._parse_match(raw)
                if match:
                    matches.append(match)
            except Exception as e:
                logger.warning(f"Failed to parse match: {e}")
                continue

        return matches

    def get_player(self, player_tag: str) -> Optional[Player]:
        """Fetch and parse player profile."""
        data = self.get_profile(player_tag)
        if not data:
            return None

        profile = data.get("profile", {})
        return self._parse_player(profile)

    def _parse_match(self, raw: dict) -> Optional[Match]:
        """Parse raw match data into Match entity."""
        # Generate unique ID from replay tag or timestamp
        match_id = raw.get("replayTag") or f"{raw.get('timestamp', 0)}_{raw.get('type', 'unknown')}"

        # Parse timestamp
        timestamp = raw.get("timestamp", 0)
        try:
            match_time = datetime.fromtimestamp(timestamp)
        except (ValueError, OSError):
            match_time = datetime.now()

        # Parse arena
        arena_info = raw.get("arena", {})
        arena = arena_info.get("name", "") if isinstance(arena_info, dict) else str(arena_info)

        # Parse game mode
        game_config = raw.get("game_config", {})
        game_mode = game_config.get("name", "") if isinstance(game_config, dict) else ""

        # Parse players
        players = []
        for p in raw.get("players", []):
            clan_info = p.get("alliance", {}) or {}
            cards = p.get("deck", []) or []

            players.append(
                MatchPlayer(
                    tag=p.get("hashtag", ""),
                    name=p.get("name", ""),
                    crowns=p.get("stars", 0) or 0,  # API uses 'stars' for crown count
                    winner=p.get("winner", 0) or 0,
                    clan_name=clan_info.get("name") if isinstance(clan_info, dict) else None,
                    clan_tag=clan_info.get("hashtag") if isinstance(clan_info, dict) else None,
                    cards=cards,
                )
            )

        return Match(
            id=match_id,
            type=raw.get("type", "unknown"),
            timestamp=match_time,
            arena=arena,
            game_mode=game_mode,
            event_tag=raw.get("eventTag"),
            deck_selection=raw.get("deckSelection"),
            is_ladder=raw.get("info", {}).get("isLadderTournament", False) if raw.get("info") else False,
            players=players,
        )

    def _parse_player(self, profile: dict) -> Player:
        """Parse raw profile data into Player entity."""
        alliance = profile.get("alliance", {}) or {}

        # Parse cards
        cards = []
        raw_cards = profile.get("cards", {})
        for card_id, card_data in raw_cards.items():
            cards.append(
                Card(
                    id=int(card_id),
                    name=card_data.get("name", ""),
                    level=card_data.get("level", 1),
                    max_level=card_data.get("maxLevel", 14),
                    elixir_cost=card_data.get("elixirCost", 0),
                    star_level=card_data.get("starLevel"),
                    evolution_level=card_data.get("evolutionLevel"),
                )
            )

        return Player(
            tag=profile.get("hashtag", ""),
            name=profile.get("name", ""),
            trophies=profile.get("trophies", 0),
            king_level=profile.get("kingLevel", 1),
            wins=profile.get("wins", 0),
            losses=profile.get("losses", 0),
            three_crown_wins=profile.get("threeCrownWins", 0),
            total_games=profile.get("games", 0),
            max_trophies=profile.get("maxscore", 0),
            clan_name=alliance.get("name") if isinstance(alliance, dict) else None,
            clan_tag=alliance.get("hashtag") if isinstance(alliance, dict) else None,
            cards_found=profile.get("cardsFound", 0),
            donations=profile.get("totalDonations", 0),
            war_day_wins=profile.get("warDayWins", 0),
            cards=cards,
        )
