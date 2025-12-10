from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
from enum import Enum


class MatchResult(Enum):
    WIN = "win"
    LOSS = "loss"
    DRAW = "draw"


@dataclass
class MatchPlayer:
    tag: str
    name: str
    crowns: int
    winner: int  # 1 = win, -1 = loss, 0 = draw
    clan_name: Optional[str] = None
    clan_tag: Optional[str] = None
    cards: list[dict] = field(default_factory=list)


@dataclass
class Match:
    id: str  # Unique identifier (replay_tag or generated)
    type: str
    timestamp: datetime
    arena: str
    game_mode: str
    players: list[MatchPlayer] = field(default_factory=list)
    event_tag: Optional[str] = None
    deck_selection: Optional[str] = None
    is_ladder: bool = False

    def get_result_for_player(self, player_tag: str) -> MatchResult:
        """Get match result for a specific player."""
        tag = player_tag.upper().lstrip("#")
        for player in self.players:
            if player.tag.upper().lstrip("#") == tag:
                if player.winner == 1:
                    return MatchResult.WIN
                elif player.winner == -1:
                    return MatchResult.LOSS
        return MatchResult.DRAW

    def get_player(self, player_tag: str) -> Optional[MatchPlayer]:
        """Get player data from match."""
        tag = player_tag.upper().lstrip("#")
        for player in self.players:
            if player.tag.upper().lstrip("#") == tag:
                return player
        return None

    @property
    def display_name(self) -> str:
        """Get human-readable match type name."""
        # Map game_mode to friendly names
        mode_names = {
            "TeamVsTeam": "2v2 Path of Legends",
            "Ladder_TopOfLadder": "Ladder",
            "CW_Battle_1v1": "Clan War 1v1",
            "CW_Duel_1v1": "Clan War Duel",
            "BoatBattle": "Boat Battle",
            "BoatBattle_1v1": "Boat Battle",
        }
        if self.game_mode in mode_names:
            return mode_names[self.game_mode]

        # Fallback to type mapping
        type_names = {
            "trail": "Path of Legends",
            "boatBattle": "Boat Battle",
            "ladder": "Ladder",
            "challenge": "Challenge",
            "tournament": "Tournament",
            "friendly": "Friendly",
        }
        return type_names.get(self.type, self.type)

    @property
    def is_2v2(self) -> bool:
        """Check if this is a 2v2 match."""
        return len(self.players) == 4 or self.game_mode == "TeamVsTeam"
